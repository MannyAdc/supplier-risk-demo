#!/bin/bash
# Restores the database dump from S3 once (M3 task T013). boot.sh runs it after the database
# container is healthy. The owner uploads the dump as filings.dump (T019).
# --single-transaction: "either all the commands complete successfully, or no changes are
# applied" [read: pg_restore]. So a chunks table means a complete restore, and the restore is
# skipped. The dump also creates the vector extension: pg_dump "will just include a CREATE
# EXTENSION command" [read: PostgreSQL "Packaging Related Objects into an Extension"].
# Run by hand (Session Manager), it needs every value that boot.sh sets, because Compose reads
# the whole compose file even to reach the db service.
set -euo pipefail
cd "$(dirname "$0")"
: "$DUMP_BUCKET" "$AWS_REGION"

restored=$(docker compose -f compose.aws.yml exec -T db psql -U filings -d filings -tAc "SELECT to_regclass('public.chunks') IS NOT NULL")
if [ "$restored" = "t" ]; then
  echo "procrisk: the database is already restored"
  exit 0
fi

echo "procrisk: restoring s3://$DUMP_BUCKET/filings.dump"
aws s3 cp --region "$AWS_REGION" "s3://$DUMP_BUCKET/filings.dump" - \
  | docker compose -f compose.aws.yml exec -T db pg_restore -U filings -d filings --no-owner --no-privileges --single-transaction
echo "procrisk: the restore finished"
