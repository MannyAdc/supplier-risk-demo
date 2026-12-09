"""Parse the downloaded 10-Ks into text, Items and chunks. Local only, no requests.

Reads data/filing_list.json and the files in data/raw/. Writes:
  data/processed/filings.jsonl   one line per filing, with the full plain text
  data/processed/chunks.jsonl    one line per chunk, with its Item and character span
  data/processed/items_report.json   Item sizes per filing, for checking the parser
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.chunking import chunk_sections  # noqa: E402
from procrisk.download import target_path  # noqa: E402
from procrisk.htmltext import html_to_text  # noqa: E402
from procrisk.items import split_items  # noqa: E402


def main() -> int:
    filings = json.loads((ROOT / "data" / "filing_list.json").read_text())
    out = ROOT / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    report = []
    n_chunks = 0
    with open(out / "filings.jsonl", "w", encoding="utf-8") as ff, \
         open(out / "chunks.jsonl", "w", encoding="utf-8") as fc:
        for f in filings:
            raw = target_path(ROOT / "data" / "raw", f).read_bytes()
            text = html_to_text(raw)
            sections = split_items(text)
            chunks = chunk_sections(text, sections)
            fiscal_year = int(f["report_date"][:4])
            ff.write(json.dumps({**f, "fiscal_year": fiscal_year,
                                 "sha256": hashlib.sha256(raw).hexdigest(),
                                 "text": text}) + "\n")
            for c in chunks:
                fc.write(json.dumps({"chunk_id": f"{f['accession']}:{c.seq:05d}",
                                     "accession": f["accession"], "ticker": f["ticker"],
                                     "fiscal_year": fiscal_year, **c.to_dict()}) + "\n")
            sizes = {}
            for s in sections:
                sizes[s.item] = sizes.get(s.item, 0) + len("\n".join(text.split("\n")[s.start:s.end]))
            report.append({"ticker": f["ticker"], "accession": f["accession"],
                           "methods": sorted({s.method for s in sections}),
                           "chars": len(text), "chunks": len(chunks), "item_chars": sizes})
            n_chunks += len(chunks)
            print(f"{f['ticker']:5} {fiscal_year} chars {len(text):>9,} chunks {len(chunks):>5} "
                  f"{','.join(report[-1]['methods'])}")
    (out / "items_report.json").write_text(json.dumps(report, indent=1))
    total_chars = sum(r["chars"] for r in report)
    print(f"Total: {len(report)} filings, {total_chars:,} characters, {n_chunks:,} chunks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
