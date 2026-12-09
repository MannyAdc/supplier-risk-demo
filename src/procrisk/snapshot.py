"""The profiles.json snapshot the pages read (M4 task 7, data-model.md, contracts/pages.md).

gather() reads the laptop's tables. assemble() builds the snapshot from those rows and keeps the
rules the pages rely on:
- the run must be a finished paid run whose own counts match the rows exported
- a quote is "checked" only if the existing quote check passed
- every theme has one row in the theme check, of the same run and title. A flagged theme
  carries the checker's verdict and reason (D50, D51)
- a named supplier or customer is shown only if its quote passed and a checker confirmed its
  role. The quote check proves the words exist, not the role (docs/checks/party-check.md). The
  owner's notes on a shown party sit next to it (config/party_notes.json), and a note on a party
  that is not shown stops the export
- the notes from research R1 sit next to the ratios they concern (config/figure_notes.json),
  and a note that matches no ratio stops the export
- no field is named for a score or a rating, and no theme uses a banned judging phrase (FR-012)
The server only serves the file. It never reads the tables.
"""
import json
import re

from .htmltext import normalize
from .quotecheck import check_quote, strip_page_headers
from .standing import BANKS

# contracts/pages.md: banned phrases, whole and case-insensitive. Words may be split by spaces or
# hyphens ("high-risk"). The page's own disclaimer, "not a credit rating", holds none of them.
JUDGING_PHRASES = ("low risk", "medium risk", "high risk", "risk score", "risk rating", "credit score",
                   "safe supplier", "risky supplier", "we recommend", "should buy", "should sell", "strong buy")
_JUDGING = [(p, re.compile(r"(?<!\w)" + r"[\s-]+".join(map(re.escape, p.split())) + r"(?!\w)", re.I))
            for p in JUDGING_PHRASES]

# Plain words for a visitor (PR #96 review, finding 8).
CHECKED_BY = {
    "themes": "Each theme was read against the filing by Claude, a different AI model from the one that wrote it.",
    "party_roles": "Each supplier or customer role was read against the filing by Claude, a different AI model "
                   "from the one that named it. Only roles it confirmed are shown.",
}


def judging_phrases(text: str) -> list:
    """The banned phrases in a text."""
    return [p for p, rx in _JUDGING if rx.search(text or "")]


def same_words(quote: str, text: str) -> bool:
    """The text has this quote's words, apart from capital letters, the closing mark and a page header inside a sentence.
    A quote that leaves text out with "..." does not count."""
    q = normalize(quote).strip("\"' ").rstrip(".").lower()
    return any(check_quote(q, t.lower()).status in ("exact", "normalized") for t in (text, strip_page_headers(text)))


def _mark_same_words(conn, rows: dict) -> dict:
    """A quote that did not pass says whether only its capital letters or its end differ."""
    accessions = {(f["ticker"], f["fiscal_year"]): f["accession"] for f in rows["filings"]}
    themes = {t["theme_id"]: accessions[t["ticker"], t["fiscal_year"]] for t in rows["themes"]}
    texts = {}
    for q in rows["quotes"]:
        if q["check_passed"] or q["theme_id"] is None:
            continue
        a = themes[q["theme_id"]]
        if a not in texts:
            texts[a] = conn.execute("SELECT text FROM filings WHERE accession = %s", (a,)).fetchone()[0]
        q["same_words"] = same_words(q["text"], texts[a])
    return rows


def gather(conn, run_id: str) -> dict:
    """The rows assemble() needs, for one paid profile run."""
    def fetch(sql, args=()):
        cur = conn.execute(sql, args)
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    run = fetch("SELECT dry_run, finished_at IS NOT NULL AS finished, error, filings_done, quotes_total, quotes_passed "
                "FROM profile_runs WHERE run_id = %s", (run_id,))
    return _mark_same_words(conn, {
        "run_id": run_id,
        "run": run[0] if run else None,
        "filings": fetch("SELECT ticker, company, fiscal_year, accession, report_date::text AS report_date, url "
                         "FROM filings ORDER BY ticker, fiscal_year"),
        "ratios": fetch("SELECT ticker, fiscal_year, ratio, accession, status, value::float AS value, reason, note, "
                        "inputs, formula FROM standing_ratios ORDER BY ticker, fiscal_year, ratio"),
        "themes": fetch("SELECT theme_id, ticker, fiscal_year, position, title, summary FROM risk_themes "
                        "WHERE run_id = %s ORDER BY ticker, fiscal_year, position", (run_id,)),
        "quotes": fetch("SELECT q.theme_id, q.party_id, q.text, q.check_passed, q.item FROM profile_quotes q "
                        "LEFT JOIN risk_themes t ON t.theme_id = q.theme_id "
                        "LEFT JOIN named_parties p ON p.party_id = q.party_id "
                        "WHERE coalesce(t.run_id, p.run_id) = %s ORDER BY q.quote_id", (run_id,)),
        "parties": fetch("SELECT p.party_id, p.ticker, f.fiscal_year, p.name, p.role FROM named_parties p "
                         "JOIN filings f ON f.accession = p.accession WHERE p.run_id = %s ORDER BY p.party_id", (run_id,)),
        "changes": fetch("SELECT ticker, kind, heading_text, fiscal_year, accession, similarity::float AS similarity, "
                         "check_passed FROM risk_changes ORDER BY ticker, kind, fiscal_year, heading_text"),
        "statuses": fetch("SELECT ticker, status, reason, unchanged, total FROM risk_compare_status ORDER BY ticker"),
    })


def check_run(rows: dict) -> None:
    """Refuse a dry, stopped or partial run, or one whose own counts differ from the rows (finding 9)."""
    run, rid = rows["run"], rows["run_id"]
    if not run or run["dry_run"] or not run["finished"] or run["error"]:
        raise ValueError(f"run {rid} is not a finished paid run without an error")
    expected = {"filings_done": len({f["accession"] for f in rows["filings"]}),
                "quotes_total": len(rows["quotes"]),
                "quotes_passed": sum(bool(q["check_passed"]) for q in rows["quotes"])}
    for k, v in expected.items():
        if run[k] != v:
            raise ValueError(f"run {rid}: {k} is {run[k]} in profile_runs but the rows give {v}")


def _number(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _inputs(inputs, accession):
    """An input's accession is kept only when it differs from the ratio's (finding 6)."""
    return [{k: _number(v) for k, v in i.items() if not (k == "accession" and v == accession)} for i in inputs or []]


def _theme_checks(rows, checks):
    """The theme check rows by theme code, after checking they belong to these themes (finding 2)."""
    titles = {f"{t['ticker']}-{t['fiscal_year']}-{t['position']}": t["title"] for t in rows["themes"]}
    by_code = {}
    for c in checks:
        if c["run"] != rows["run_id"]:
            raise ValueError(f"{c['theme']}: the theme check is of another run ({c['run']})")
        if titles.get(c["theme"]) != c["title"]:
            raise ValueError(f"{c['theme']}: the theme check's title does not match the theme")
        if c["theme"] in by_code:
            raise ValueError(f"{c['theme']}: two theme check rows")
        by_code[c["theme"]] = c
    missing = sorted(set(titles) - set(by_code))
    if missing:
        raise ValueError(f"no theme check row for {', '.join(missing)}")
    return by_code


def _role_checks(rows, party_checks, passed_parties):
    """The role check rows by (ticker, year, name), one for each party whose quote passed (finding 1)."""
    by_key = {}
    for c in party_checks:
        key = (c["ticker"], c["fiscal_year"], c["name"])
        if c["run"] != rows["run_id"]:
            raise ValueError(f"{key}: the role check is of another run ({c['run']})")
        if key in by_key:
            raise ValueError(f"{key}: two role check rows")
        by_key[key] = c
    missing = sorted(set(passed_parties) - set(by_key))
    if missing:
        raise ValueError(f"no role check row for {', '.join(n for _, _, n in missing)}")
    for key, c in by_key.items():
        if key not in passed_parties:
            raise ValueError(f"{key}: the role check matches no party with a passed quote")
        if passed_parties[key]["role"] != c["role"]:
            raise ValueError(f"{key}: the role check's role does not match the party")
    return by_key


def _party_notes(party_notes, shown):
    """The owner's notes by (ticker, year, name), each on a party that is shown and in plain facts."""
    by_key = {}
    for n in party_notes:
        key = (n["ticker"], n["fiscal_year"], n["name"])
        if key not in shown:
            raise ValueError(f"party note for {n['ticker']} {n['fiscal_year']} {n['name']} matches no shown party")
        found = judging_phrases(n["text"])
        if found:
            raise ValueError(f"party note for {n['name']}: banned judging phrase {found} (contracts/pages.md)")
        if key in by_key:
            raise ValueError(f"{key}: two party notes")
        by_key[key] = n["text"]
    return by_key


def assemble(rows: dict, sectors: dict, names: dict, checks: list, figure_notes: list, party_checks: list,
             party_notes: list) -> dict:
    """The snapshot as a dict. `sectors` is config/sectors.json's companies, `names` the aliases of
    config/companies.json (the first is the display name), `checks` the lines of
    docs/checks/theme-check.jsonl, `figure_notes` the notes of config/figure_notes.json,
    `party_checks` the lines of docs/checks/party-check.jsonl and `party_notes` the notes of
    config/party_notes.json."""
    check_run(rows)
    theme_checks = _theme_checks(rows, checks)
    quotes_by_theme, quotes_by_party = {}, {}
    for q in rows["quotes"]:
        key = (quotes_by_theme, q["theme_id"]) if q["theme_id"] is not None else (quotes_by_party, q["party_id"])
        # item is "1A" only when the quote passed and is also inside the Item 1A text (profiles.py).
        # The page says "Item 1A" only then (PR #97 review, finding 3).
        key[0].setdefault(key[1], []).append({"text": q["text"], "checked": bool(q["check_passed"]),
                                              "item": q["item"] if q["check_passed"] else None,
                                              "same_words": bool(q.get("same_words"))})
    passed_parties = {}
    for p in rows["parties"]:
        quote = next((q for q in quotes_by_party.get(p["party_id"], []) if q["checked"]), None)
        if quote is not None:
            passed_parties[(p["ticker"], p["fiscal_year"], p["name"])] = {**p, "quote": quote["text"], "item": quote["item"]}
    role_checks = _role_checks(rows, party_checks, passed_parties)
    shown = {k for k, c in role_checks.items() if c["verdict"] == "right"}
    notes_by_party = _party_notes(party_notes, shown)

    ratio_keys = {(r["ticker"], r["fiscal_year"], r["ratio"]) for r in rows["ratios"]}
    for n in figure_notes:
        for ratio in n["ratios"]:
            if (n["ticker"], n["fiscal_year"], ratio) not in ratio_keys:
                raise ValueError(f"figure note for {n['ticker']} {n['fiscal_year']} {ratio} matches no ratio")

    companies = []
    for t in sorted({f["ticker"] for f in rows["filings"]}):
        if t not in sectors:
            raise KeyError(f"{t}: no sector in config/sectors.json")
        filings = [f for f in rows["filings"] if f["ticker"] == t]
        themes = []
        for th in (x for x in rows["themes"] if x["ticker"] == t):
            code = f"{t}-{th['fiscal_year']}-{th['position']}"
            found = judging_phrases(th["title"] + " " + th["summary"])
            if found:
                raise ValueError(f"{code}: banned judging phrase {found} (contracts/pages.md)")
            check = theme_checks[code]
            themes.append({"fiscal_year": th["fiscal_year"], "position": th["position"], "title": th["title"],
                           "summary": th["summary"], "quotes": quotes_by_theme.get(th["theme_id"], []),
                           "check": {"verdict": check["verdict"], "reason": check["reason"]} if check["flag"] else None})
        ratios = []
        for r in (x for x in rows["ratios"] if x["ticker"] == t):
            notes = [n["text"] for n in figure_notes
                     if n["ticker"] == t and n["fiscal_year"] == r["fiscal_year"] and r["ratio"] in n["ratios"]]
            ratios.append({"fiscal_year": r["fiscal_year"], "ratio": r["ratio"], "accession": r["accession"],
                           "status": r["status"], "value": r["value"], "reason": r["reason"], "note": r["note"],
                           "formula": r["formula"], "inputs": _inputs(r["inputs"], r["accession"]),
                           "figure_notes": notes})
        all_parties = [p for p in rows["parties"] if p["ticker"] == t]
        parties = []
        for p in all_parties:
            key = (t, p["fiscal_year"], p["name"])
            if key in shown:
                parties.append({"fiscal_year": p["fiscal_year"], "name": p["name"], "role": p["role"],
                                "quote": passed_parties[key]["quote"], "item": passed_parties[key]["item"],
                                "note": notes_by_party.get(key)})
        status = next((s for s in rows["statuses"] if s["ticker"] == t), None)
        changes = [c for c in rows["changes"] if c["ticker"] == t]
        companies.append({
            "ticker": t, "name": names.get(t, [t])[0], "legal_name": filings[0]["company"],
            "sector": sectors[t]["sector"], "bank": t in BANKS,
            "filings": [{"fiscal_year": f["fiscal_year"], "accession": f["accession"],
                         "report_date": f["report_date"], "url": f["url"]} for f in filings],
            "ratios": ratios, "themes": themes, "parties": parties,
            "parties_left_out": len(all_parties) - len(parties),
            "risk_changes": {
                "status": status["status"] if status else "not_compared",
                "reason": status["reason"] if status else "no compare was run",
                "unchanged": status["unchanged"] if status else 0, "total": status["total"] if status else 0,
                "added": [{"heading": c["heading_text"], "fiscal_year": c["fiscal_year"], "checked": bool(c["check_passed"])}
                          for c in changes if c["kind"] == "added"],
                "removed": [{"heading": c["heading_text"], "fiscal_year": c["fiscal_year"], "checked": bool(c["check_passed"])}
                            for c in changes if c["kind"] == "removed"]},
        })
    return {"schema": 1, "profile_run": rows["run_id"], "checked_by": CHECKED_BY, "companies": companies}


def write(path, snap: dict) -> None:
    """Keys sorted and no indent, so the file stays small for a phone (finding 6)."""
    path.write_text(json.dumps(snap, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
