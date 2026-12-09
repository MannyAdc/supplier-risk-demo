"""M7's decisions from the logs of scripts/m7_runs.py (specs/006-judge-fix/measurement-rules.md, sections 2 and 3). No model call.

Usage:
    python scripts/compare_m7_runs.py practice --out <file>              # the 48 M6 questions: both judges, decides nothing
    python scripts/compare_m7_runs.py allowance --out <file>             # SC-B's allowance from measured noise, before the unseal,
                                                                         # written once to eval/results/m7_allowance.json
    python scripts/compare_m7_runs.py new-set --out <file> [--drop ID]   # SC-A and SC-C on the 24 hidden questions
    python scripts/compare_m7_runs.py made-up                            # free: the tools on made-up answers over all 24
    python scripts/compare_m7_runs.py m9 --set m6|m7 --out <file> [--drop ID]   # M9: every level, exact and F1 (specs/014-judge-year-check)
SC-B and the rest of SC-C on the M5 set and the 50 old questions: scripts/harm_check_m6.py --m7 (rules, section 3), which reads
the allowance from that file only.

score_answers.correct decides every answer, with the grader's grades on the M5, M6 and M7 sets (D66) and M2's scoring
with no grader on the 50 old questions. Every log must hold each question once with the settings of its level
(m7_runs.problems). A result file is never overwritten.
"""
import argparse
import importlib.util
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from procrisk import route_scoring as rs, testset  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


runs = _load("m7_runs")
c5 = _load("compare_m5_runs")
score_answers = c5.score_answers

LIST_KINDS = ("many", "many_two_years")              # SC-A decides on these 20 questions
NUMBER_KIND = "level2"                               # the 4 number questions, reported apart
P_LIMIT = 0.05
QUESTION_CAP_USD = 0.25                              # SC-C
PASS_SHARE, TRIALS, SEED = 0.9, 20_000, 20261206      # SC-B's allowance: a harmless change passes at least 9 times in 10
NOISE_BASE = "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl"   # the saved M6 run of 3 Dec 2026 (D88)
ROUTE_LOGS = {"m5": "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl", "test": "eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl"}
HARM_SETS = ("m5", "test")


def per_filing(r: dict) -> bool:
    """A per-filing path: the only paths the judge touches. "outside" is a refusal with no search and no judge."""
    return r.get("path") not in (None, "", "level2", "outside")


def still_sealed(seal: Path = ROOT / "eval" / "test_set_m7_seal.json") -> bool:
    return json.loads(seal.read_text(encoding="utf-8")).get("unsealed") is not True


def lenient(rows: dict, keys: dict, which: str, ok: dict) -> int:
    """How many answers are right by the scorer (`ok`, with the grades), or by m8_answers.right_or_stated, which also
    takes a right number that stands only in the answer's text. It is shown next to the scorer and decides nothing,
    because it accepts more (rules, section 2). A choice answer is read only through the scorer, as D66 asks."""
    import m8_answers
    return sum(ok[q] or (k["answer_kind"] != "choice" and m8_answers.right_or_stated(m8_answers.key_of(k, which), json.dumps(rows[q]["reply"])))
               for q, k in keys.items())


def answers(which: str, variant: str, model: str, folder: Path = runs.FOLDER) -> dict:
    """Question ID to the finished answer of one level. Stops when the log is not complete or has other settings."""
    questions = testset.questions(runs.SETS[which], ROOT)
    found = [p for p in runs.problems(questions, which, model, variant == "L4-m7", folder, m9=variant == runs.M9)
             if p.startswith(f"{variant}:")]
    if found:
        raise ValueError(f"the {variant} log of the {which} set cannot be compared: {found[0]}")
    return runs.finished(runs.log_path(variant, which, folder))


def grades_of(log_file: Path) -> dict:
    p = c5.grades_path(log_file)
    return json.loads(p.read_text(encoding="utf-8"))["grades"] if p.exists() else {}


def right(which: str, rows: dict, keys: dict, grades: dict, aliases: dict) -> dict:
    """Question ID to right or wrong, by score_answers.correct. The M5, M6 and M7 sets read choice answers through their
    grades (compare_m5_runs.results stops on a missing one). The 50 old questions keep M2's scoring, with no grader."""
    log = [rows[q] for q in keys]
    if score_answers.needs_grades(runs.SETS[which]):
        return c5.results(log, keys, grades, aliases)
    return {r["qid"]: bool(score_answers.correct(keys[r["qid"]], r["reply"], aliases)) for r in log}


def paired(a: dict, b: dict, qs) -> tuple:
    only_a = sum(1 for q in qs if a[q] and not b[q])
    only_b = sum(1 for q in qs if b[q] and not a[q])
    return only_a, only_b, rs.mcnemar(only_a, only_b)


# SC-A and SC-C, on the new set.

def sc_a(ok7: dict, ok6: dict, keys: dict) -> dict:
    """M7's Level 4 answers more of the 20 list questions right than M6's, and fewer on neither kind. "Better" needs an
    exact McNemar p below 0.05 on these 20 questions too."""
    qs = [q for q, k in keys.items() if k["qtype"] in LIST_KINDS]
    kinds = {kind: (sum(ok7[q] for q in qs if keys[q]["qtype"] == kind), sum(ok6[q] for q in qs if keys[q]["qtype"] == kind),
                    sum(keys[q]["qtype"] == kind for q in qs)) for kind in LIST_KINDS}
    a, b = sum(ok7[q] for q in qs), sum(ok6[q] for q in qs)
    only7, only6, p = paired(ok7, ok6, qs)
    passed = a > b and all(x >= y for x, y, _ in kinds.values())
    return {"n": len(qs), "m7": a, "m6": b, "kinds": kinds, "only7": only7, "only6": only6, "p": p, "passed": passed,
            "said": "better" if passed and p < P_LIMIT else "no clear difference"}


def cost_stopped(r: dict) -> bool:
    return any(s.get("kind") == "cost_stop" for s in r.get("steps", []))


def sc_c(logs: dict) -> dict:
    """No question costs more than USD 0.25, and none stopped at the limit (rules, section 3)."""
    over = sorted((name, r["qid"]) for name, rows in logs.items() for r in rows.values()
                  if r["cost_usd"] > QUESTION_CAP_USD + 1e-9 or cost_stopped(r))
    top = {name: max(r["cost_usd"] for r in rows.values()) for name, rows in logs.items()}
    return {"most": top, "over": over, "passed": not over}


def judge_field_problems(logs: dict) -> list[str]:
    """Each Level 4 answer must name the judge it stands for (the judge field)."""
    return [f"{name} {q}: judge {r.get('judge')!r}" for name, rows in logs.items() if name.startswith("L4-")
            for q, r in rows.items() if r.get("judge") != name.removeprefix("L4-")]


def new_set_report(rows: dict, keys: dict, grades: dict, aliases: dict, drop=()) -> str:
    unknown = [q for q in drop if q not in keys]
    if unknown:
        raise ValueError(f"--drop {unknown}: not a question of the set")
    bad = judge_field_problems(rows)
    if bad:
        raise ValueError(f"the judge field does not match: {bad[0]}")
    keys = {q: k for q, k in keys.items() if q not in drop}
    ok = {v: right("m7", rows[v], keys, grades[v], aliases) for v in rows}
    a = sc_a(ok["L4-m7"], ok["L4-m6"], keys)
    out = [f"Left out after the owner's checks: {', '.join(sorted(drop))}"] if drop else []
    out.append(f"SC-A ({a['n']} list questions): M7 judge {a['m7']}, M6 judge {a['m6']}; right only with M7 {a['only7']}, "
               f"only with M6 {a['only6']}, exact McNemar p = {a['p']:.3g}: " + ("passed" if a["passed"] else "failed")
               + f". Said: {a['said']}")
    for kind, (x, y, n) in a["kinds"].items():
        out.append(f"  {kind}: M7 judge {x} of {n}, M6 judge {y} of {n}" + ("  <- fewer" if x < y else ""))
    out.append("  Luck alone meets SC-A's rule 26 to 33 percent of the time, so a pass decides the default only (rules, section 3).")
    numbers = [q for q, k in keys.items() if k["qtype"] == NUMBER_KIND]
    out.append(f"Number questions, apart ({len(numbers)}): " + ", ".join(f"{v} {sum(ok[v][q] for q in numbers)}" for v in rows))
    out.append("Shown next to the scorer, decides nothing: right_or_stated takes " + ", ".join(f"{v} {lenient(rows[v], keys, 'm7', ok[v])}" for v in rows))
    c = sc_c({v: {q: rows[v][q] for q in keys} for v in ("L4-m6", "L4-m7", "L3")})
    out.append("SC-C on the new set: the most one question cost, USD: " + ", ".join(f"{v} {x:.4f}" for v, x in c["most"].items())
               + f" (limit {QUESTION_CAP_USD:.2f}): " + ("passed" if c["passed"] else f"failed {c['over']}"))
    out.append("Per question (qid, kind, then right or wrong at each level, then the Level 4 paths):")
    mark = {True: "right", False: "wrong"}
    for q, k in keys.items():
        out.append(f"  {q} {k['qtype']}: " + ", ".join(f"{v} {mark[ok[v][q]]}" for v in rows)
                   + f"; {rows['L4-m6'][q].get('path')}, {rows['L4-m7'][q].get('path')}")
    out.append("One run per side. A gain of one or two questions may be noise (rules, section 3).")
    return "\n".join(out)


# M9 (specs/014-judge-year-check, the measurement rules). Exact stays the headline, F1 is shown next to it.

EARLIER = "6 and 7 Dec 2026"     # the day of the saved logs of every level but L4-m9
M7_LEFT_OUT = "M7-L-01"           # left out of every M7 result after the owner's checks (D124)


def list_questions(keys: dict) -> list:
    return [q for q, k in keys.items() if k["qtype"] in LIST_KINDS]


def listed(reply: dict, aliases: dict) -> set:
    return set() if reply.get("refused") else score_answers.to_tickers(reply.get("companies"), aliases)


def company_errors(rows: dict, keys: dict, aliases: dict) -> int:
    """Each wrongly listed company plus each missed key company, over the list questions (rule 3b)."""
    return sum(len(listed(rows[q]["reply"], aliases) ^ set(keys[q]["answer"])) for q in list_questions(keys))


def mean_f1(rows: dict, keys: dict, aliases: dict) -> float:
    qs = list_questions(keys)
    return sum(score_answers.set_f1(keys[q], rows[q]["reply"], aliases) for q in qs) / len(qs) if qs else 0.0


def score(ok: dict, rows: dict, keys: dict, aliases: dict) -> float:
    """The score out of len(keys): the F1 of each list question plus 1 or 0 for each other question (the owner's choice for
    the README, 8 Dec 2026). Exact stays in the report next to it."""
    lq = set(list_questions(keys))
    return sum(score_answers.set_f1(keys[q], rows[q]["reply"], aliases) if q in lq else float(bool(ok[q])) for q in keys)


def practice_m9(ok: dict, rows: dict, keys: dict, aliases: dict) -> dict:
    """Rule 3: (a) at least as many exact list answers as L4-m7, (b) fewer company errors, (c) at least as many right on the
    other questions. Each pair is (L4-m9, L4-m7)."""
    lq = list_questions(keys)
    other = [q for q in keys if q not in lq]
    a = (sum(ok[runs.M9][q] for q in lq), sum(ok["L4-m7"][q] for q in lq))
    b = (company_errors(rows[runs.M9], keys, aliases), company_errors(rows["L4-m7"], keys, aliases))
    c = (sum(ok[runs.M9][q] for q in other), sum(ok["L4-m7"][q] for q in other))
    return {"a": a, "b": b, "c": c, "passed": a[0] >= a[1] and b[0] < b[1] and c[0] >= c[1]}


def m9_report(which: str, rows: dict, keys: dict, grades: dict, aliases: dict, drop=()) -> str:
    unknown = [q for q in drop if q not in keys]
    if unknown:
        raise ValueError(f"--drop {unknown}: not a question of the set")
    bad = judge_field_problems(rows)
    if bad:
        raise ValueError(f"the judge field does not match: {bad[0]}")
    if which == "m7" and M7_LEFT_OUT in keys and M7_LEFT_OUT not in drop:
        raise ValueError(f"the m7 set is scored without {M7_LEFT_OUT} (D124, spec rule 5): add --drop {M7_LEFT_OUT}")
    keys = {q: k for q, k in keys.items() if q not in drop}
    ok = {v: right(which, rows[v], keys, grades[v], aliases) for v in rows}
    lq = list_questions(keys)
    numbers = [q for q, k in keys.items() if k["qtype"] == NUMBER_KIND]
    out = [f"Left out: {', '.join(sorted(drop))}"] if drop else []
    out.append(f"M9 on the {which} set ({len(keys)} questions, {len(lq)} list questions). Exact is the headline, mean F1 over the "
               f"list questions is shown next to it. Every level but {runs.M9} is its saved run of {EARLIER}, an earlier day.")
    for v in rows:
        out.append(f"  {v}: exact {sum(ok[v].values())} of {len(keys)}, list questions exact {sum(ok[v][q] for q in lq)} of "
                   f"{len(lq)}, number questions exact {sum(ok[v][q] for q in numbers)} of {len(numbers)}, mean F1 {mean_f1(rows[v], keys, aliases):.3f}, company errors {company_errors(rows[v], keys, aliases)}, "
                   f"score out of {len(keys)} {score(ok[v], rows[v], keys, aliases):.2f}")
    if which == "m6":
        p = practice_m9(ok, rows, keys, aliases)
        out.append(f"Practice rule: {'passed' if p['passed'] else 'failed'}. (a) exact list answers {p['a'][0]} against "
                   f"{p['a'][1]}, (b) company errors {p['b'][0]} against {p['b'][1]}, (c) right on the other questions "
                   f"{p['c'][0]} against {p['c'][1]} (L4-m9 against L4-m7).")
        out.append("Neither set is unseen, and a tie on (a) passes, so a pass is a guard before the final run, not proof of a gain.")
    else:
        only9, only7, pv = paired(ok[runs.M9], ok["L4-m7"], lq)
        a, b = sum(ok[runs.M9][q] for q in lq), sum(ok["L4-m7"][q] for q in lq)
        said = "better" if a > b and pv < P_LIMIT else "worse" if a < b else "no clear difference"
        out.append(f"Paired on the {len(lq)} list questions: right only with m9 {only9}, only with m7 {only7}, exact McNemar "
                   f"p = {pv:.3g}. Said: {said}. One run per side, and few questions.")
    c = sc_c({runs.M9: {q: rows[runs.M9][q] for q in keys}})
    out.append(f"SC-C: the most one {runs.M9} question cost USD {c['most'][runs.M9]:.4f} (limit {QUESTION_CAP_USD:.2f}): "
               + ("passed" if c["passed"] else f"failed {c['over']}"))
    return "\n".join(out)


# SC-B: the allowance, before the unseal, then the harm check.

def noise(new: dict, base: dict, keys: dict, grades_new: dict, grades_base: dict, aliases: dict) -> dict:
    """Changes between right and wrong, on the M6 questions that both runs of the M6 judge sent to a per-filing path. No
    change counts as one, so the allowance is never zero by luck."""
    qs = {q: keys[q] for q in keys if per_filing(new[q]) and per_filing(base[q])}
    a, b = right("m6", new, qs, grades_new, aliases), right("m6", base, qs, grades_base, aliases)
    changed = sum(a[q] != b[q] for q in qs)
    return {"n": len(qs), "changed": changed, "rate": max(changed, 1) / len(qs)}


def harm_groups(route_logs: dict) -> dict:
    """(set, kind) to the number of questions that took a per-filing path in the saved logs (34 of the M5 set and 18 of
    the 50 old questions)."""
    out: dict = {}
    for which, rows in route_logs.items():
        for r in rows:
            if not r.get("failed") and per_filing(r):
                out[(which, r["qtype"])] = out.get((which, r["qtype"]), 0) + 1
    return out


def pass_share(groups: dict, rate: float, allowance: int, trials: int = TRIALS, seed: int = SEED) -> float:
    """How often a harmless change passes every limit together: the total and each kind lose at most `allowance` more
    answers than they win. Each question changes with the measured chance, and a change is a loss half of the time."""
    r = random.Random(seed)
    sizes = list(groups.values())
    passed = 0
    for _ in range(trials):
        nets = []
        for n in sizes:
            net = 0
            for _ in range(n):
                if r.random() < rate:
                    net += 1 if r.random() < 0.5 else -1
            nets.append(net)
        passed += sum(nets) <= allowance and all(x <= allowance for x in nets)
    return passed / trials


def allowance(groups: dict, rate: float) -> int:
    """The smallest number with which a harmless change passes at least 9 times in 10."""
    n = 0
    while pass_share(groups, rate, n) < PASS_SHARE:
        n += 1
    return n


def sc_b(ok7: dict, ok6: dict, kinds: dict, allowed: int) -> dict:
    """The right answers of the M6 judge minus those of the M7 judge, in total and on each kind, at most the allowance."""
    nets = {}
    for kind in sorted(set(kinds.values())):
        qs = [q for q in kinds if kinds[q] == kind]
        nets[kind] = (sum(ok6[q] for q in qs) - sum(ok7[q] for q in qs), len(qs))
    total = sum(n for n, _ in nets.values())
    return {"nets": nets, "total": total, "losses": sorted(q for q in kinds if ok6[q] and not ok7[q]),
            "wins": sorted(q for q in kinds if ok7[q] and not ok6[q]),
            "passed": total <= allowed and all(n <= allowed for n, _ in nets.values())}


def harm_report(per_set: dict, allowed: int) -> str:
    """per_set: set to (rows of L4-m7, rows of L4-m6, rows of L3, keys, grades by level, aliases)."""
    deciding, ok7, ok6, ok3, apart, shown = {}, {}, {}, {}, [], []
    for which, (r7, r6, r3, keys, grades, aliases) in per_set.items():
        bad = judge_field_problems({"L4-m7": r7, "L4-m6": r6})
        if bad:
            raise ValueError(f"the judge field does not match: {bad[0]}")
        a7, a6, a3 = (right(which, rows, keys, grades[v], aliases) for v, rows in (("L4-m7", r7), ("L4-m6", r6), ("L3", r3)))
        shown += [f"{which} L4-m7 {lenient(r7, keys, which, a7)}", f"{which} L4-m6 {lenient(r6, keys, which, a6)}"]
        for q in keys:
            key = (which, q)
            ok7[key], ok6[key], ok3[key] = a7[q], a6[q], a3[q]
            if per_filing(r7[q]) and per_filing(r6[q]):
                deciding[key] = (which, keys[q]["qtype"])
            else:
                apart.append(key)
    s = sc_b(ok7, ok6, deciding, allowed)
    out = [f"SC-B on {len(deciding)} questions that both judges sent to a per-filing path (allowance {allowed}):"]
    for (which, kind), (net, n) in s["nets"].items():
        out.append(f"  {which} {kind}: {n} questions, M6 judge minus M7 judge {net}" + ("  <- over the allowance" if net > allowed else ""))
    out.append(f"  Total: M6 judge minus M7 judge {s['total']}: " + ("passed" if s["passed"] else "failed"))
    out.append(f"  Lost with the M7 judge: {len(s['losses'])} {[f'{w}:{q}' for w, q in s['losses']]}")
    out.append(f"  Won with the M7 judge: {len(s['wins'])} {[f'{w}:{q}' for w, q in s['wins']]}")
    out.append("  What a pass shows: no harm seen, not no harm. A judge that loses 5 percent of its answers would still pass about "
               "5 to 7 times in 10 (rules, section 3).")
    out.append(f"Shown apart, decides nothing: {len(apart)} questions with another path; right with M7 judge "
               f"{sum(ok7[k] for k in apart)}, M6 judge {sum(ok6[k] for k in apart)}")
    out.append(f"Level 3, shown, decides nothing: {sum(ok3[k] for k in deciding)} of the {len(deciding)} deciding questions right")
    out.append("Shown next to the scorer, decides nothing: right_or_stated takes " + ", ".join(shown))
    # The rest of SC-C (rules, sections 2 and 3): every question of the harm-check runs, both judges, both sets.
    c = sc_c({f"{which} {v}": rows for which, (r7, r6, *_rest) in per_set.items() for v, rows in (("L4-m7", r7), ("L4-m6", r6))})
    out.append("SC-C on the harm-check runs: the most one question cost, USD: " + ", ".join(f"{n} {x:.4f}" for n, x in c["most"].items())
               + f" (limit {QUESTION_CAP_USD:.2f}): " + ("passed" if c["passed"] else f"failed {c['over']}"))
    return "\n".join(out)


# The practice test on the 48 M6 questions: both judges, filing by filing. It decides nothing.

def evidence_filings(key: dict) -> set:
    ev = key.get("evidence") or []
    if isinstance(ev, str):
        import ast
        ev = ast.literal_eval(ev)
    return {e["accession"] for e in ev if e.get("accession")}


def judged(r: dict) -> dict:
    """Accession to the judge's final verdict, for each filing judged."""
    return {s["inputs"]["accession"]: s["outputs"].get("final_verdict", s["outputs"].get("verdict"))
            for s in r.get("steps", []) if s.get("kind") == "judge" and s.get("ok") is not False}


def filing_check(rows: dict, keys: dict) -> dict:
    """Yes on the key's evidence filings, and yes on the other filings judged, over the list questions."""
    yes_ev = n_ev = yes_other = n_other = 0
    for q, k in keys.items():
        if k.get("answer_kind") != "set":
            continue
        ev = evidence_filings(k)
        for acc, verdict in judged(rows[q]).items():
            if acc in ev:
                n_ev, yes_ev = n_ev + 1, yes_ev + (verdict == "yes")
            else:
                n_other, yes_other = n_other + 1, yes_other + (verdict == "yes")
    return {"evidence": (yes_ev, n_ev), "other": (yes_other, n_other)}


def practice_report(rows: dict, keys: dict, grades: dict, aliases: dict) -> str:
    bad = judge_field_problems({v: rows[v] for v in ("L4-m6", "L4-m7")})
    if bad:
        raise ValueError(f"the judge field does not match: {bad[0]}")
    ok = {v: right("m6", rows[v], keys, grades[v], aliases) for v in rows}
    out = ["The 48 M6 questions, after seeing the questions (D89). This decides nothing in section 3 of the rules."]
    out.append("Right answers: " + ", ".join(f"{v} {sum(ok[v].values())} of {len(keys)}" for v in rows))
    kinds = sorted({k["qtype"] for k in keys.values()})
    for kind in kinds:
        qs = [q for q in keys if keys[q]["qtype"] == kind]
        out.append(f"  {kind} ({len(qs)}): " + ", ".join(f"{v} {sum(ok[v][q] for q in qs)}" for v in rows))
    out.append("Shown next to the scorer, decides nothing: right_or_stated takes " + ", ".join(f"{v} {lenient(rows[v], keys, 'm6', ok[v])}" for v in rows))
    for v in ("L4-m6", "L4-m7"):
        f = filing_check(rows[v], keys)
        out.append(f"{v}, filing by filing: yes on {f['evidence'][0]} of {f['evidence'][1]} evidence filings, "
                   f"yes on {f['other'][0]} of {f['other'][1]} other filings judged")
    a, b = sum(ok["L4-m7"].values()), sum(ok["L4-m6"].values())
    out.append("The M7 judge got fewer right than the M6 judge: the owner decides before the unseal whether to go on."
               if a < b else "The M7 judge got at least as many right as the M6 judge.")
    return "\n".join(out)


# The free check before any paid run on the new set (D86's step).

def made_up_rows(keys: dict, variants: tuple, wrong: bool = False) -> dict:
    """Made-up answers in the shape of real ones: the key's own answer, or a refusal."""
    rows = {}
    for v in variants:
        rows[v] = {}
        for q, k in keys.items():
            reply = {"answer": "Not found.", "refused": True} if wrong else made_up_reply(k)
            rows[v][q] = {"qid": q, "qtype": k["qtype"], "reply": reply, "quotes": [], "steps": [], "cost_usd": 0.01,
                          "path": k.get("expected_path") or "level2", "judge": v.removeprefix("L4-") if v.startswith("L4-") else None}
    return rows


def made_up_reply(k: dict) -> dict:
    kind = k["answer_kind"]
    if kind == "set":
        return {"answer": "These companies.", "companies": list(k["answer"]), "refused": False}
    if kind in ("number", "change"):
        value = k["answer"]["change"] if kind == "change" else k["answer"]
        scale = score_answers.unit_scale(k["question"])
        return {"answer": "A figure.", "value": float(value) * scale, "refused": False}
    if kind == "choice":
        return {"answer": k["answer"], "refused": False}
    if kind == "terms":
        return {"answer": " ".join(k["answer"]), "refused": False}
    return {"answer": str(k["answer"]), "refused": False}


def made_up_check(keys: dict, aliases: dict) -> list[str]:
    """The comparison runs over all 24 on made-up answers: right answers are all right, refusals all wrong."""
    variants = ("L3", "L4-m6", "L4-m7")
    grades = {v: {q: {"choice": k["answer"], "source": "made-up"} for q, k in keys.items() if k["answer_kind"] == "choice"} for v in variants}
    found = []
    for wrong in (False, True):
        rows = made_up_rows(keys, variants, wrong)
        ok = {v: right("m7", rows[v], keys, grades[v] if not wrong else {}, aliases) for v in variants}
        bad = [q for v in variants for q, x in ok[v].items() if x == wrong]
        if bad:
            found.append(f"{'refusals' if wrong else 'right answers'}: {len(bad)} scored the other way, the first {bad[0]}")
        new_set_report(rows, keys, grades, aliases)
    return found


# The allowance is written once, before the unseal, and SC-B reads it from this file only (rules, section 3).
ALLOWANCE_FILE = ROOT / "eval" / "results" / "m7_allowance.json"


def write_allowance(record: dict, file: Path = ALLOWANCE_FILE) -> None:
    if not still_sealed():
        raise ValueError("the M7 set is unsealed. The allowance is fixed before the unseal (rules, section 3)")
    if file.exists():
        raise ValueError(f"{file.name} exists. The allowance is fixed once")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({**record, "sealed_when_written": True}, indent=2) + "\n", encoding="utf-8")


def read_allowance(file: Path = ALLOWANCE_FILE, committed=None) -> int:
    """The allowance from the file the allowance step wrote before the unseal. It must be committed as it is, so a number
    typed or changed after the answers were seen shows in the history and stops SC-B."""
    import m8_hidden
    if not file.exists():
        raise ValueError(f"{file.name} is missing: run `compare_m7_runs.py allowance` before the unseal, and commit its file")
    rel = file.resolve().relative_to(ROOT.resolve()).as_posix() if file.resolve().is_relative_to(ROOT.resolve()) else str(file)
    if not (committed or (lambda: m8_hidden.committed(ROOT, rel)))():
        raise ValueError(f"{file.name} differs from its committed version")
    record = json.loads(file.read_text(encoding="utf-8"))
    if record.get("sealed_when_written") is not True or not isinstance(record.get("allowance"), int):
        raise ValueError(f"{file.name} was not written by the allowance step before the unseal")
    return record["allowance"]


def harm_text(model: str, aliases: dict, folder: Path = runs.FOLDER) -> str:
    """SC-B and the rest of SC-C on the M5 set and the 50 old questions. scripts/harm_check_m6.py --m7 prints it."""
    per_set = {}
    for which in HARM_SETS:
        got = {v: (answers(which, v, model, folder), grades_of(runs.log_path(v, which, folder))) for v in ("L4-m7", "L4-m6", "L3")}
        per_set[which] = (got["L4-m7"][0], got["L4-m6"][0], got["L3"][0], {q["qid"]: q for q in testset.questions(runs.SETS[which], ROOT)},
                          {v: g for v, (_, g) in got.items()}, aliases)
    return harm_report(per_set, read_allowance())


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="M7's decisions from the logs of scripts/m7_runs.py. SC-B: scripts/harm_check_m6.py --m7.")
    ap.add_argument("what", choices=("practice", "allowance", "new-set", "made-up", "m9"))
    ap.add_argument("--set", choices=("m6", "m7"), help="for m9: the set")
    ap.add_argument("--out", help="result file, never overwritten")
    ap.add_argument("--drop", action="append", default=[], help="a question left out after the owner's checks (rules, section 5)")
    args = ap.parse_args(argv)
    if args.what != "made-up" and not args.out:
        ap.error("--out is needed")
    if (args.what == "m9") != (args.set is not None):
        ap.error("--set goes with m9, and m9 needs it")
    return args


def main(argv=None) -> int:
    from procrisk import config
    args = parse_args(argv)
    if args.out and Path(args.out).exists():
        print(f"Stopped: {args.out} exists. Nothing is overwritten.", file=sys.stderr)
        return 2
    config.load_env()
    model = config.model("ANSWER_MODEL")
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]

    def keys_of(which):
        return {q["qid"]: q for q in testset.questions(runs.SETS[which], ROOT)}

    def level(which, v):
        return answers(which, v, model), grades_of(runs.log_path(v, which))

    try:
        if args.what == "made-up":
            found = made_up_check(keys_of("m7"), aliases)
            print("Made-up answers: " + ("every answer scored as expected over all 24." if not found else f"{len(found)} problems: {found}"))
            return 1 if found else 0
        if args.what == "practice":
            keys = keys_of("m6")
            got = {v: level("m6", v) for v in runs.variants("m6", False)}
            text = practice_report({v: r for v, (r, _) in got.items()}, keys, {v: g for v, (_, g) in got.items()}, aliases)
        elif args.what == "allowance":
            if not still_sealed():
                raise ValueError("the M7 set is unsealed. The allowance is fixed before the unseal (rules, section 3)")
            if ALLOWANCE_FILE.exists():
                raise ValueError(f"{ALLOWANCE_FILE.name} exists. The allowance is fixed once")
            keys = keys_of("m6")
            new, g_new = level("m6", "L4-m6")
            base = {r["qid"]: r for r in c5.read_log(ROOT / NOISE_BASE)}
            nz = noise(new, base, keys, g_new, grades_of(ROOT / NOISE_BASE), aliases)
            groups = harm_groups({w: c5.read_log(ROOT / p) for w, p in ROUTE_LOGS.items()})
            n = allowance(groups, nz["rate"])
            share = pass_share(groups, nz["rate"], n)
            write_allowance({"allowance": n, "noise_changed": nz["changed"], "noise_questions": nz["n"], "rate": nz["rate"], "pass_share": share,
                             "groups": {f"{w} {k}": n_ for (w, k), n_ in sorted(groups.items())}, "trials": TRIALS, "seed": SEED})
            text = (f"Noise: {nz['changed']} of {nz['n']} M6 questions on a per-filing path changed between right and wrong between the "
                    f"M6 judge's run of today and {NOISE_BASE} (counted as at least 1: rate {nz['rate']:.3f}).\n"
                    f"Groups: {', '.join(f'{w} {k} {n_}' for (w, k), n_ in sorted(groups.items()))}.\n"
                    f"Allowance: {n} (a harmless change passes {share:.2f} of {TRIALS} trials, seed {SEED}). "
                    f"Written to {ALLOWANCE_FILE.relative_to(ROOT).as_posix()}. Commit it before the unseal.")
        elif args.what == "m9":
            keys = keys_of(args.set)
            got = {v: level(args.set, v) for v in runs.variants(args.set, False) + (runs.M9,)}
            text = m9_report(args.set, {v: r for v, (r, _) in got.items()}, keys, {v: g for v, (_, g) in got.items()}, aliases, drop=args.drop)
        else:
            keys = keys_of("m7")
            got = {v: level("m7", v) for v in runs.variants("m7", False)}
            text = new_set_report({v: r for v, (r, _) in got.items()}, keys, {v: g for v, (_, g) in got.items()}, aliases, drop=args.drop)
    except (ValueError, testset.SealError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    header = " ".join(["scripts/compare_m7_runs.py", args.what] + ([f"--set {args.set}"] if args.set else []) + [f"--drop {q}" for q in args.drop])
    Path(args.out).write_text(header + "\n\n" + text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
