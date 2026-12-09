"""Small probe: which Free-plan Bedrock models follow the project's core instruction?

Task: answer from a passage and copy one exact sentence as the quote, as JSON.
Passages are SYNTHETIC (a made-up company), written only for this probe. Checks:
  quote_ok  = the quoted text appears exactly in the passage
  fact_ok   = the answer contains the expected key fact
Prints a compact table and token counts. No keys or account IDs are printed.

Usage: python scripts/model_probe.py <model-id> [<model-id> ...]
"""
import json
import re
import sys
import time

import boto3
from botocore.exceptions import ClientError

PROFILE, REGION = "proc-risk-assess", "ap-southeast-2"

ITEMS = [
    {
        "passage": (
            "Example Corp buys its specialty resin from one supplier, Northfield Materials, which "
            "provided 62% of our resin purchases in fiscal 2025. If Northfield cannot deliver, "
            "we may need up to nine months to qualify another source. We have no long-term "
            "supply contract with Northfield."
        ),
        "question": "What share of its resin purchases came from the single supplier in fiscal 2025?",
        "fact": "62%",
    },
    {
        "passage": (
            "Revenue for fiscal 2025 was $4.8 billion, an increase of 7% from $4.5 billion in fiscal 2024. "
            "The increase was driven mainly by higher subscription renewals in North America. "
            "Research and development expense was $610 million, or 12.7% of revenue."
        ),
        "question": "What was research and development expense in fiscal 2025?",
        "fact": "$610 million",
    },
    {
        "passage": (
            "Our credit facility matures on March 31, 2028 and contains a covenant requiring a "
            "net leverage ratio of no more than 3.5 to 1.0. As of the end of fiscal 2025 our net "
            "leverage ratio was 2.1 to 1.0. We have never failed to comply with this covenant."
        ),
        "question": "What is the maximum net leverage ratio allowed by the credit facility covenant?",
        "fact": "3.5",
    },
    {
        "passage": (
            "We sell our products to distributors and directly to large retailers. In fiscal 2025, "
            "our largest customer, Brightline Retail, accounted for 18% of net sales. The loss of "
            "Brightline Retail could materially reduce our revenue."
        ),
        "question": "Which customer accounted for the largest share of net sales, and what share?",
        "fact": "18%",
    },
]

SYSTEM = (
    "Answer using only the passage. Reply with JSON only, no other text: "
    '{"answer": "<short answer>", "quote": "<one exact sentence copied unchanged from the passage>"}'
)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def main() -> None:
    session = boto3.Session(profile_name=PROFILE, region_name=REGION)
    rt = session.client("bedrock-runtime")
    for model in sys.argv[1:]:
        qok = fok = parsed = errs = 0
        tin = tout = 0
        t0 = time.time()
        note = ""
        for it in ITEMS:
            try:
                resp = rt.converse(
                    modelId=model,
                    system=[{"text": SYSTEM}],
                    messages=[{"role": "user", "content": [{"text": f"Passage:\n{it['passage']}\n\nQuestion: {it['question']}"}]}],
                    inferenceConfig={"maxTokens": 2000},
                )
            except ClientError as exc:
                errs += 1
                note = exc.response["Error"]["Code"]
                continue
            usage = resp.get("usage", {})
            tin += usage.get("inputTokens", 0)
            tout += usage.get("outputTokens", 0)
            blocks = resp["output"]["message"]["content"]
            text = "".join(b.get("text", "") for b in blocks)
            try:
                data = json.loads(text[text.index("{"): text.rindex("}") + 1])
                parsed += 1
            except ValueError:
                continue
            if norm(str(data.get("quote", ""))) and norm(str(data.get("quote", ""))) in norm(it["passage"]):
                qok += 1
            if norm(it["fact"]) in norm(str(data.get("answer", ""))):
                fok += 1
        n = len(ITEMS)
        print(f"{model:44s} json {parsed}/{n} quote_ok {qok}/{n} fact_ok {fok}/{n} errors {errs} "
              f"tokens in/out {tin}/{tout} secs {time.time() - t0:.0f} {note}")


if __name__ == "__main__":
    main()
