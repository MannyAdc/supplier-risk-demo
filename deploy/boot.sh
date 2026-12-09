#!/bin/bash
# Starts the demo on every boot (M3 task T013). procrisk-start (the template's user data) runs
# it after it has pulled the image the owner chose (/proc-risk-assess/image-tag) and copied this
# folder out of it. The 4-hour stop is a separate unit, procrisk-stop.service. It passes
# API_IMAGE, AWS_REGION, DOMAIN and DUMP_BUCKET. Facts: docs/DECISIONS.md, D37.
# No secret is printed. The two parameters live in this process's environment and the
# containers' environment (research R5), so Docker also keeps them in its root-only container
# settings on the encrypted disk (security review 2, finding 7).
set -euo pipefail
cd "$(dirname "$0")"
: "$API_IMAGE" "$AWS_REGION" "$DOMAIN" "$DUMP_BUCKET"   # set -u stops here if one is missing

# The boot time starts the spending period (security review 1, finding 4), in the format the
# API's check accepts.
PERIOD_START=$(date -u +%Y-%m-%dT%H:%M:%S+00:00)
ACCESS_CODE=$(aws ssm get-parameter --region "$AWS_REGION" --name /proc-risk-assess/access-code --with-decryption --query Parameter.Value --output text)
POSTGRES_PASSWORD=$(aws ssm get-parameter --region "$AWS_REGION" --name /proc-risk-assess/db-password --with-decryption --query Parameter.Value --output text)
export API_IMAGE AWS_REGION DOMAIN DUMP_BUCKET PERIOD_START ACCESS_CODE POSTGRES_PASSWORD

docker compose -f compose.aws.yml up -d --wait db
# A failed restore still starts the API: it then answers "starting", which the owner can see.
# After a good restore, schema.sql brings later tables and indexes to a server that already has
# data (security review 2, finding 6). Every statement is IF NOT EXISTS. Never after a failed
# restore: an empty chunks table would make restore_db.sh skip every later restore.
if ./restore_db.sh; then
  # -X ignores any psqlrc file, -q keeps the "already exists, skipping" notices out of the log.
  docker compose -f compose.aws.yml exec -T db psql -X -q -v ON_ERROR_STOP=1 -U filings -d filings < schema.sql \
    || echo "procrisk: applying schema.sql failed" >&2
else
  echo "procrisk: the restore failed; /health will keep answering starting" >&2
fi
# Recreated at every boot, so the API gets this boot's PERIOD_START (PR #54 review).
# --no-deps leaves the running database alone.
docker compose -f compose.aws.yml up -d --force-recreate --no-deps api caddy
echo "procrisk: started $API_IMAGE with the period from $PERIOD_START"
