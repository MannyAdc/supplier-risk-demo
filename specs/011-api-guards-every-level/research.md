# Research: The API's guards hold at every level

## R1. Which changed files are frozen

- **Decision**: `wiring.py` gets a step in the `m7` chain and a first step in `m7_measure.changed`. `wiring4.py` gets a step in the `m7` chain and one more in `m7_measure.changed`. `api.py` is not frozen.
- **Rationale**: a script over `eval/level3_freeze.json` on 7 Dec 2026 finds `wiring.py` in the Level 3 files, the `m7` chain and `m7_measure.files`, and `wiring4.py` in `m6.files`, the `m7` chain, `m7_measure.files` and `m7_measure.changed` [tested]. Each frozen file's later changes are recorded in those chains, as PR #221 and PR #225 did.
- **Alternatives considered**: bound the check only in `api.py`, around the frozen code. Not possible: the check runs inside `make_level2_answer`, and the module imports `check_quote` itself, so the API has no way in without an option.

## R2. Where the gap is

- **Decision**: the Level 2 path of Levels 3 and 4 calls `answer.check_quotes(reply, ..., filing_texts, check_quote)` in `wiring.make_level2_answer` (line 110), with no limit and no cache. Levels 0 to 2 call `api.check_quotes_bounded`.
- **Rationale**: read on 7 Dec 2026 [tested]. Three bug hunters found it apart from each other. Their synthetic probes gave about 8 to 16 seconds of CPU for 25 to 40 quotes against 8 filings [tested by the hunters, no AWS].
- **Alternatives considered**: bound it inside `answer.check_quotes`. That module is frozen with Level 3 and is used by evaluation runs too, so their recorded results could change (FR-003).

## R3. One cache, not three

- **Decision**: the cache of cleaned filing text moves from a local in `create_app` to a module-level dict that Levels 0 to 4 share.
- **Rationale**: one cleaned copy of the 40 filings is about 18 MB (`check_quotes_bounded` docstring). Separate caches for Levels 3 and 4 would hold up to three copies on a small server. The checker cleans up only the filings of the retrieved chunks, so the cache fills one filing at a time: cleaning up all 40 at once took about 7 seconds of CPU on the real filings [tested by the second review].
- **Alternatives considered**: a cache per level. More memory for no gain.
