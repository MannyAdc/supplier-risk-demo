"""Cut the reports in other ways and embed the pieces, for the offline tuning (M8 step 3). COSTS MONEY.

Usage:
    python scripts/m8_variants.py --dry-run                     # counts and cost, free
    python scripts/m8_variants.py p1000 --confirm-cost          # after the owner's yes on the cost (AGENTS.md rule 6)

The versions, for the reports of the 14 tuning companies only (a tuning question searches one company):
- p1000, p500: pieces of about 1,000 and 500 characters, cut like today's (chunking.chunk_sections)
- tables: one paragraph or one table per piece. A heading stays with what follows it, and every part of a long
  table repeats its heading rows. (Its first version, "paragraph", cut tables from their years. D101.)
- noline: today's pieces, without the company, year and Item line in the embedded text

Each version goes to data/processed/m8_tune/<name>/ (git-ignored), in the files scripts/tune_search.py reads.
Every piece also names the piece of today that holds it ("parent").

The run stops at the first error and before the cost limit, with no retry. Finished pieces are kept in
rows.ids and rows.f32, so a later run, after the owner's yes, pays only for the rest. Titan is called by a few
threads at once, because one call at a time would take hours.
"""
import argparse
import json
import os
import re
import sys
import threading
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import chunking, config, embed  # noqa: E402
from procrisk.chunking import Chunk  # noqa: E402
from procrisk.items import split_items  # noqa: E402

CONFIRM = {"AMD", "CAT", "COST", "GOOGL", "INTC", "XOM"}     # the seeded draw: nothing is tuned on them
OUT = ROOT / "data" / "processed" / "m8_tune"
SIZES = {"p1000": (1000, 1500, 200), "p500": (500, 750, 100)}
VERSIONS = (*SIZES, "tables", "noline", "today")       # "today" only for the new companies, which are not in the database
DIMS, WORKERS, MIN_PARAGRAPH, MAX_PIECE, MAX_LABEL = 1024, 4, 200, 2000, 120
_FIGURE = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?%?")
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")


class CostLimit(RuntimeError):
    """The next call could pass the approved cost."""


def sized_chunks(text, sections, size, biggest, overlap):
    saved = chunking.TARGET_CHARS, chunking.MAX_CHARS, chunking.OVERLAP_MAX_CHARS
    chunking.TARGET_CHARS, chunking.MAX_CHARS, chunking.OVERLAP_MAX_CHARS = size, biggest, overlap
    try:
        return chunking.chunk_sections(text, sections)
    finally:
        chunking.TARGET_CHARS, chunking.MAX_CHARS, chunking.OVERLAP_MAX_CHARS = saved


def _figure_row(line: str) -> bool:
    """A table row with at least one figure that is not a year."""
    cells = [c.strip() for c in line.split("|")]
    return "|" in line and any(_FIGURE.fullmatch(c) and not _YEAR.fullmatch(c) for c in cells)


def _blocks(lines, sec) -> list:
    """The Item as ("text", [line]) and ("table", [lines]) blocks. A label line inside a table, such as "(In
    millions)", stays in it. A heading row with years after figures starts a new table."""
    idx = [i for i in range(sec.start, sec.end) if lines[i].strip()]
    out, p = [], 0
    while p < len(idx):
        if "|" not in lines[idx[p]]:
            out.append(("text", [idx[p]]))
            p += 1
            continue
        q, figures = p, False
        while q < len(idx):
            line = lines[idx[q]]
            if "|" in line:
                if figures and not _figure_row(line) and _YEAR.search(line):
                    break                                       # the years of the next table
                figures = figures or _figure_row(line)
            elif len(line) > MAX_LABEL or q + 1 == len(idx) or not _figure_row(lines[idx[q + 1]]):
                break                                           # not a label between two rows
            q += 1
        out.append(("table", idx[p:q]))
        p = q
    return out


def _table_parts(rows: list, limit: int) -> list:
    """One table as parts of at most `limit` characters: (lines, first row, last row). Every part starts with
    the heading rows, unless they are longer than a quarter of the limit."""
    cut = next((n for n, r in enumerate(rows) if _figure_row(r)), len(rows))
    head = rows[:cut] if len("\n".join(rows[:cut])) <= limit // 4 else []
    if len(head) == len(rows):
        return [(head, 0, len(rows) - 1)]
    parts, start, size = [], len(head), 0
    for n in range(len(head), len(rows)):
        if n > start and size + len(rows[n]) + 1 > limit:
            parts.append((head + rows[start:n], 0 if not parts else start, n - 1))
            start, size = n, 0
        size += len(rows[n]) + 1
    return parts + [(head + rows[start:], 0 if not parts else start, len(rows) - 1)]


def paragraph_chunks(text, sections) -> list[Chunk]:
    """One paragraph or one table per piece. A short line, such as a heading, stays with what follows it, and
    a short rest at the end of an Item stays with the piece before. A long table is cut between rows, and every
    part repeats its heading rows, so a figure never loses its year."""
    lines = text.split("\n")
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line) + 1)
    out: list[Chunk] = []
    for sec in sections:
        pieces, waiting = [], []                                  # (start, end, text); short lines for the next block
        for kind, block in _blocks(lines, sec):
            start, end = offsets[block[0]], offsets[block[-1]] + len(lines[block[-1]])
            if kind == "text" and end - start < MIN_PARAGRAPH:
                waiting.append(block[0])
                continue
            lead = [lines[i] for i in waiting]
            first = offsets[waiting[0]] if waiting else start
            if kind == "text":
                for n, (at, part) in enumerate(chunking._pieces(lines[block[0]], start)):
                    pieces.append((first if n == 0 else at, at + len(part), "\n".join((lead if n == 0 else []) + [part])))
            else:
                for n, (part, a, b) in enumerate(_table_parts([lines[i] for i in block], MAX_PIECE)):
                    body = "\n".join((lead if n == 0 else []) + part)
                    pieces.append((first if n == 0 else offsets[block[a]], offsets[block[b]] + len(lines[block[b]]), body))
            waiting = []
        if waiting:
            rest = "\n".join(lines[i] for i in waiting)
            if pieces and len(pieces[-1][2]) + len(rest) < MAX_PIECE:
                s, _, body = pieces[-1]
                pieces[-1] = (s, offsets[waiting[-1]] + len(lines[waiting[-1]]), body + "\n" + rest)
            else:
                pieces.append((offsets[waiting[0]], offsets[waiting[-1]] + len(lines[waiting[-1]]), rest))
        for start, end, body in pieces:
            out.append(Chunk(len(out), sec.item, sec.title, sec.method, start, end, body))
    return out


def parent_of(today: list, start: int, end: int) -> str:
    """The ID of today's piece that holds the span, or else the one with the largest overlap."""
    whole = [c for c in today if c["char_start"] <= start and c["char_end"] >= end]
    if whole:
        return whole[-1]["chunk_id"]
    return max(today, key=lambda c: min(end, c["char_end"]) - max(start, c["char_start"]))["chunk_id"]


def wanted(ticker: str, companies: str) -> bool:
    """companies: "tune" for the 14 tuning companies, "confirm" for the other 6 (confirm.md, step 1), "new" for
    the 4 companies the project has never used (confirm.md, step 2)."""
    return companies == "new" or (ticker in CONFIRM) == (companies == "confirm")


def sources(companies: str) -> tuple[Path, Path]:
    """(today's pieces, the filing texts) of a group of companies."""
    if companies == "new":
        folder = ROOT / "data" / "processed" / "m8_new"
        return folder / "chunks.jsonl", folder / "filings.jsonl"
    return OUT / "today" / "chunks.jsonl", ROOT / "data" / "processed" / "filings.jsonl"


def build(name: str, companies: str = "tune") -> list[dict]:
    """The pieces of one version, with their parents, for one group of companies."""
    today: dict = {}
    pieces, filings = sources(companies)
    with open(pieces, encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            if wanted(c["ticker"], companies):
                today.setdefault(c["accession"], []).append(c)
    if name in ("noline", "today"):
        return [{**c, "parent": c["chunk_id"]} for cs in today.values() for c in cs]
    out = []
    with open(filings, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["accession"] not in today:
                continue
            sections = split_items(r["text"])
            chunks = paragraph_chunks(r["text"], sections) if name == "tables" else sized_chunks(r["text"], sections, *SIZES[name])
            for c in chunks:
                out.append({"chunk_id": f"{r['accession']}:{name}:{c.seq:05d}", "accession": r["accession"], "ticker": r["ticker"],
                            "fiscal_year": r["fiscal_year"], **c.to_dict(),
                            "parent": parent_of(today[r["accession"]], c.char_start, c.char_end)})
    return out


def texts_for(name: str, rows: list) -> dict:
    """chunk ID -> the text Titan gets."""
    if name == "noline":
        return {r["chunk_id"]: r["text"] for r in rows}
    companies = {f["accession"]: f["company"] for f in json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))}
    new = json.loads((ROOT / "config" / "m8_new_companies.json").read_text(encoding="utf-8"))["companies"]
    companies.update({f["accession"]: c["company"] for c in new for f in c["filings"]})
    return {r["chunk_id"]: chunking.embed_input(r, companies[r["accession"]], r["fiscal_year"]) for r in rows}


def _token_lines(folder) -> list:
    path = Path(folder) / "rows.tokens"
    return path.read_text(encoding="utf-8").split() if path.exists() else []


def tokens_spent(folder) -> int:
    """The tokens all runs of this version have used, as far as they were saved."""
    return sum(int(x) for x in _token_lines(folder))


def embed_rows(rows, text_of, embedder, folder, dims, usd_per_token, cap, workers=WORKERS) -> int:
    """Embed the rows that have no vector yet. Returns the tokens used by this run. The first error, or the
    cost limit, stops every thread. The cost limit covers all runs of the folder (rows.tokens)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    done = set((folder / "rows.ids").read_text(encoding="utf-8").split()) if (folder / "rows.ids").exists() else set()
    todo = iter([r for r in rows if r["chunk_id"] not in done])
    before, spent = tokens_spent(folder), [int(x) for x in _token_lines(folder)]
    lock, stop, state = threading.Lock(), threading.Event(), {"tokens": before, "largest": max(spent, default=0), "error": None}

    def work():
        while not stop.is_set():
            with lock:
                r = next(todo, None)
                if r is None:
                    return
                if (state["tokens"] + state["largest"] * workers) * usd_per_token > cap:
                    state["error"] = state["error"] or CostLimit(f"stopped before USD {cap}")
                    stop.set()
                    return
            try:
                vector, tokens = embedder.embed(text_of(r), dims)
            except Exception as e:                        # first error stops the run (AGENTS.md rule 6)
                with lock:
                    state["error"] = state["error"] or e
                stop.set()
                return
            with lock:
                with open(folder / "rows.f32", "ab") as f:
                    array("f", vector).tofile(f)
                with open(folder / "rows.tokens", "a", encoding="utf-8") as f:
                    f.write(f"{tokens}\n")
                with open(folder / "rows.ids", "a", encoding="utf-8") as f:
                    f.write(r["chunk_id"] + "\n")
                state["tokens"] += tokens
                state["largest"] = max(state["largest"], tokens)

    threads = [threading.Thread(target=work, daemon=True) for _ in range(workers)]
    for t in threads:
        t.start()
    try:
        for t in threads:
            t.join()
    finally:
        stop.set()                                         # also on Ctrl+C: no new call starts
    if state["error"]:
        raise state["error"]
    return state["tokens"] - before


def finish(rows, folder) -> None:
    """Put the embedded rows in the order of `rows`: vector_ids.json and vectors.f32 for searchlab.Corpus."""
    folder = Path(folder)
    ids = (folder / "rows.ids").read_text(encoding="utf-8").split()
    place = {i: n for n, i in enumerate(ids)}
    missing = [r["chunk_id"] for r in rows if r["chunk_id"] not in place]
    if missing:
        raise ValueError(f"{len(missing)} pieces have no vector yet")
    size = (folder / "rows.f32").stat().st_size // len(ids)
    with open(folder / "rows.f32", "rb") as src, open(folder / "vectors.f32", "wb") as out:
        for r in rows:
            src.seek(place[r["chunk_id"]] * size)
            out.write(src.read(size))
    (folder / "vector_ids.json").write_text(json.dumps([r["chunk_id"] for r in rows]), encoding="utf-8")


def parse_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("version", nargs="?", choices=VERSIONS)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-cost", action="store_true", help="only after the owner's yes on the cost")
    ap.add_argument("--cap", type=float, default=0.15, help="the most USD this run may spend")
    ap.add_argument("--companies", choices=("tune", "confirm", "new"), default="tune",
                    help="confirm: the 6 companies left out of the tuning, in <version>_confirm. new: the 4 companies the project "
                         "has never used, in <version>_new (confirm.md)")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.dry_run == args.confirm_cost or (args.confirm_cost and not args.version):
        print("Give --dry-run, or one version and --confirm-cost.", file=sys.stderr)
        return 2
    config.load_env()
    model_id = config.model("EMBED_MODEL")
    price = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"][model_id]["input_per_million"] / 1e6
    total = 0.0
    if args.version == "today" and args.companies != "new":
        print("Stopped: today's pieces of these companies are already in the database.", file=sys.stderr)
        return 2
    for name in ([args.version] if args.version else [n for n in VERSIONS if n != "today" or args.companies == "new"]):
        rows = build(name, args.companies)
        texts = texts_for(name, rows)
        usd = sum(len(t) for t in texts.values()) / 4.1 * price           # about 4.1 characters a token (D13)
        total += usd
        print(f"{name}: {len(rows):,} pieces, about USD {usd:.3f} ({model_id})")
        if args.confirm_cost:
            import boto3
            session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                    region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
            client = session.client("bedrock-runtime", config=embed.no_retry_config())
            folder = OUT / (name if args.companies == "tune" else f"{name}_{args.companies}")
            try:
                used = embed_rows(rows, lambda r: texts[r["chunk_id"]], embed.TitanEmbedder(client, model_id), folder, DIMS, price, args.cap)
            except Exception as e:                                          # noqa: BLE001
                print(f"Stopped: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
                print(f"{name}: {tokens_spent(folder):,} tokens saved as spent so far, USD {tokens_spent(folder) * price:.4f}")
                return 1
            finish(rows, folder)
            with open(folder / "chunks.jsonl", "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows)
            for n in ("questions", "question_vectors", "old_search") if args.companies == "tune" else ():
                (folder / f"{n}.json").write_bytes((OUT / "today" / f"{n}.json").read_bytes())
            print(f"{name}: embedded, {used:,} tokens, USD {used * price:.4f}")
    if args.dry_run:
        print(f"together: about USD {total:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
