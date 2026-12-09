# API image for the filings Q&A demo. Data loading and evaluation run from the host with the
# scripts; this image only serves the API.
# No syntax directive: the Dockerfile frontend built into BuildKit is used, not an image pulled
# by a moving tag at every build (security review 2, finding 8, D43). CI uses the pinned
# BuildKit; a laptop build uses Docker Desktop's own BuildKit version.
# The base image is pinned by its multi-platform index digest, not only the tag, which can move
# (security review 1, finding 8). Read from Docker Hub's API on 26 Nov 2026 (python:3.13-slim,
# last updated 24 Nov 2026). Update the digest on purpose, with a new pull request.
FROM python:3.13-slim@sha256:7249d5587b78209a006dc4a3b5340678f84ea729239193aa559962cd8c1fce50

WORKDIR /app
# Every package pinned to one version with its SHA-256 hashes (made with uv, see the file's
# header). pip refuses any file whose hash does not match.
COPY requirements.lock .

# On machines where antivirus re-signs HTTPS, pass a full CA bundle as the build
# secret "extra_ca" (see docker-compose.yml). It is used for pip and then as the
# trust store of the app. Without it, the image uses the standard certifi bundle.
# The secret is mounted root-only (0400), so it is installed with mode 0644 for
# the non-root app user.
RUN --mount=type=secret,id=extra_ca \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install --no-cache-dir --require-hashes -r requirements.lock && \
    if [ -s /run/secrets/extra_ca ]; then install -m 0644 /run/secrets/extra_ca /app/ca-bundle.pem; \
    else python -c "import certifi, shutil; shutil.copy(certifi.where(), '/app/ca-bundle.pem')"; fi
ENV AWS_CA_BUNDLE=/app/ca-bundle.pem \
    REQUESTS_CA_BUNDLE=/app/ca-bundle.pem

COPY src/ src/
# Only the config files the API reads. The folder also holds local-only files, such as the
# git-ignored names list for the secret scan, which must never enter an image (AGENTS.md
# rule 2, security review 1 finding 2).
COPY config/companies.json config/prices.json config/
COPY db/ db/
# The start files for the AWS instance travel with the image, so they always match this commit
# (owner's choice, 27 Nov 2026). procrisk-start copies them out on every boot (M3 task T013).
COPY --chmod=0755 deploy/boot.sh deploy/restore_db.sh deploy/
COPY deploy/compose.aws.yml deploy/Caddyfile deploy/
COPY db/schema.sql deploy/

ENV PYTHONPATH=/app/src
EXPOSE 8000
# Runs as a non-root user.
RUN useradd --create-home app
USER app
# The git commit, shown by GET /version (FR-011). CI passes it with --build-arg. A build
# without it (on the laptop) shows "unknown". It comes last, so a new commit rebuilds only
# these lines, and a value that is not a full SHA fails the build, not the instance.
ARG GIT_COMMIT=""
RUN [ -z "$GIT_COMMIT" ] || echo "$GIT_COMMIT" | grep -Eq '^[0-9a-f]{40}$' || { echo "GIT_COMMIT must be a full 40-character lowercase commit SHA" >&2; exit 1; }
ENV GIT_COMMIT=$GIT_COMMIT
CMD ["uvicorn", "procrisk.api:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "src"]
