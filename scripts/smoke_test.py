"""S0 smoke test: can this laptop call Bedrock with the limited project key?

Prints only: the IAM user name, success or failure of each call, vector length,
and AWS error codes with long digit strings masked. It never prints keys or the
account ID. Credentials come from the named profile in the AWS credentials file.

Usage:
    python scripts/smoke_test.py                 # identity + embedding
    python scripts/smoke_test.py <claude-model-id>   # also one Claude call
"""
import json
import os
import re
import sys

import boto3
from botocore.exceptions import ClientError, NoCredentialsError, ProfileNotFound
from dotenv import load_dotenv

# Settings come from .env (see .env.example). No model name is hard-coded here.
load_dotenv(override=False)
PROFILE = os.environ.get("AWS_PROFILE", "proc-risk-assess")
REGION = os.environ.get("AWS_REGION", "ap-southeast-2")  # Sydney
EMBED_MODEL = os.environ.get("EMBED_MODEL", "")


def mask(text: str) -> str:
    """Hide 12-digit account IDs and anything that looks like a key."""
    text = re.sub(r"\b\d{12}\b", "<account-id>", text)
    return re.sub(r"\b(AKIA|ASIA)[A-Z0-9]{12,}\b", "<key-id>", text)


def report(step: str, exc: Exception) -> None:
    if isinstance(exc, ClientError):
        err = exc.response.get("Error", {})
        print(f"{step} FAILED: {err.get('Code')} | {mask(str(err.get('Message')))}")
    else:
        print(f"{step} FAILED: {type(exc).__name__} | {mask(str(exc))[:200]}")


def main() -> int:
    if not EMBED_MODEL:
        print("EMBED_MODEL is not set. Copy .env.example to .env and fill it in.")
        return 1
    try:
        session = boto3.Session(profile_name=PROFILE, region_name=REGION)
    except ProfileNotFound as exc:
        report("profile", exc)
        return 1

    # 1. Who am I? (needs no special permission)
    try:
        arn = session.client("sts").get_caller_identity()["Arn"]
        print("1 identity OK, user:", arn.split("/")[-1])
    except (ClientError, NoCredentialsError) as exc:
        report("1 identity", exc)
        return 1

    runtime = session.client("bedrock-runtime")

    # 2. One embedding call
    try:
        resp = runtime.invoke_model(
            modelId=EMBED_MODEL,
            body=json.dumps({"inputText": "supplier concentration risk", "dimensions": 256, "normalize": True}),
            contentType="application/json",
            accept="application/json",
        )
        vector = json.loads(resp["body"].read())["embedding"]
        print("2 embedding OK, vector length:", len(vector))
    except ClientError as exc:
        report("2 embedding", exc)

    # 3. One text-model call (any model), only if a model ID was given
    if len(sys.argv) > 1:
        model_id = sys.argv[1]
        try:
            resp = runtime.converse(
                modelId=model_id,
                messages=[{"role": "user", "content": [{"text": "Reply with the single word: ready"}]}],
                inferenceConfig={"maxTokens": 20},
            )
            # Some models put a reasoning block first, so join every text block.
            text = "".join(b.get("text", "") for b in resp["output"]["message"]["content"])
            usage = resp.get("usage", {})
            print("3 model call OK, reply:", text.strip()[:40], "| tokens in/out:", usage.get("inputTokens"), usage.get("outputTokens"))
        except ClientError as exc:
            report("3 model call", exc)
    else:
        print("3 model call SKIPPED (no model ID given)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
