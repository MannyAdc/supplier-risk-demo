"""Answer a question with a Bedrock text model, at retrieval Level 0, 1 or 2.

Level 0 gives the model no excerpts (baseline: what does it know on its own?).
Levels 1 and 2 give it the retrieved chunks, each labelled with its chunk id.

The model must reply with JSON that includes exact quotes and the chunk id each
quote came from. Every quote is then checked against the filing text with
quotecheck.check_quote. That check proves the quote exists in the filing. It
does not prove that the quote supports the answer.

The tool explains filings. The system prompt forbids investment advice.
"""
import json
import re

SYSTEM = (
    "You answer questions about US listed companies from excerpts of their SEC 10-K filings. "
    "You explain what the filings say. You never give investment advice, price targets or "
    "recommendations to buy, sell or hold.\n"
    "Reply with one JSON object and nothing else:\n"
    '{"answer": "short answer in plain English",\n'
    ' "value": a number if the question asks for an amount, a count or a change, in full units '
    '(US dollars or people, e.g. 45600000000 for $45,600 million). For a change, give the signed difference '
    '(negative for a decrease), also in full units: a decrease of $1,250 million is -1250000000, '
    'never -1250. For a ratio or a percentage, give the number in the form the question asks for. '
    'Else null,\n'
    ' "companies": a list of tickers if the question asks which companies, else [],\n'
    ' "quotes": [{"chunk_id": "id of the excerpt", "quote": "words copied exactly from that excerpt"}],\n'
    ' "refused": true if the excerpts do not contain the answer or the numbers needed to compute it, '
    'else false}\n'
    "Copy every quote word for word from one excerpt. Do not change numbers or wording. "
    "Use one to three short quotes that support the answer."
)

LEVEL0_NOTE = ("No excerpts are given for this question, so the rule about excerpts does not apply. Answer from your own knowledge, "
               'and set "refused" to true only if you do not know the answer. '
               "Give quotes only if you can reproduce the filing's exact words; otherwise leave quotes empty.")


def build_prompt(question: str, chunks: list[dict] | None) -> str:
    if not chunks:
        return f"{LEVEL0_NOTE}\n\nQuestion: {question}"
    parts = [f"[chunk_id: {c['chunk_id']} | {c['ticker']} | fiscal year {c['fiscal_year']} | Item {c['item']}]\n"
             f"{c['text']}" for c in chunks]
    return "Excerpts:\n\n" + "\n\n".join(parts) + f"\n\nQuestion: {question}"


def call_model(runtime, model_id: str, prompt: str, max_tokens: int = 800, system: str = SYSTEM) -> dict:
    resp = runtime.converse(
        modelId=model_id,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
    )
    # Some models put a reasoning block first, so join the text blocks only.
    text = "".join(b.get("text", "") for b in resp["output"]["message"]["content"])
    usage = resp.get("usage", {})
    return {"text": text, "input_tokens": usage.get("inputTokens", 0),
            "output_tokens": usage.get("outputTokens", 0), "stop_reason": resp.get("stopReason")}


def _clear_refused(value) -> bool | None:
    """The model's `refused` as true, false or missing. A model can write a word such as "partly" here. Only a
    clear yes is a refusal, because the page hides the answer of a refusal, and the answer was paid for."""
    if value is None or isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "yes", "1")


def parse_reply(text: str) -> dict:
    """The JSON object in the reply. A reply that is not valid JSON counts as a format failure."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {"format_error": True}
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"format_error": True}
    if not isinstance(obj, dict):
        return {"format_error": True}
    obj.setdefault("quotes", [])
    obj.setdefault("companies", [])
    if "refused" in obj:
        obj["refused"] = _clear_refused(obj["refused"])
    obj["format_error"] = False
    return obj


def check_quotes(reply: dict, chunks_by_id: dict, filing_texts: dict, check_quote) -> list[dict]:
    """Quote check for every quote in the reply.

    in_filing: the quote exists in the filing of the cited chunk (or, at Level 0
    where nothing is cited, in any filing of the corpus for the question's companies).
    in_cited_chunk: the quote is inside the very excerpt the model cited.
    """
    out = []
    for item in reply.get("quotes", []) or []:
        if not isinstance(item, dict):
            continue
        quote, cid = str(item.get("quote", "")), str(item.get("chunk_id", ""))
        chunk = chunks_by_id.get(cid)
        if chunk:
            accessions = [chunk["accession"]]
        elif chunks_by_id:
            # A chunk id that was not retrieved: check only the retrieved filings,
            # so a quote from some other company cannot count as found.
            accessions = sorted({c["accession"] for c in chunks_by_id.values()})
        else:
            accessions = list(filing_texts)   # Level 0: nothing was cited
        statuses = [check_quote(quote, filing_texts[a]).status for a in accessions if a in filing_texts]
        best = next((s for s in ("exact", "normalized", "fragments") if s in statuses),
                    statuses[0] if statuses else "not_found")
        in_chunk = bool(chunk) and check_quote(quote, chunk["text"]).found
        out.append({"chunk_id": cid, "quote": quote, "status": best, "in_cited_chunk": in_chunk})
    return out
