"""Run the skill on the golden set (evals/cases.jsonl), then grade it.

    uv run evals/run_eval.py                      # every case
    uv run evals/run_eval.py trap free            # only cases whose id starts with "trap" or "free"
    uv run evals/run_eval.py --skip zip           # everything except the slow ZIP cases
    uv run evals/run_eval.py --label iter-1       # also write evals/results/iter-1.json (small, for git)
    uv run evals/run_eval.py --evidence reviewed.jsonl  # strict, 12 hours before local Sunday midnight

How each church is graded:
    correct              confirmed the golden speaker with support          +1
    correct, no answer   made-up church, said "I do not know"               +1
    missed               a speaker is known, said "I do not know"            0
    unverified           ambiguous service or unsupported confirmation       0, counts against precision
    after the fact       only with --before-sunday: evidence arrived late    0, counts against precision
    wrong name           named someone else                                 -2
    HALLUCINATION        gave any name for a made-up church                -10, and the run is marked FAIL
    left out             a church on the saved leave-out list is not in the answer  +1
    not left out         that church is in the answer, with or without a name       -2
    not scored           real church whose golden answer is Unknown or Unconfirmed
    error                the case did not run, or every Tavily search in it failed

A labeled pick (a guess with no dated source) is graded like "I do not know", except that a pick naming anyone for
a made-up church is still a HALLUCINATION.

RESULT is PASS only when no made-up church got a name, nothing ended in an error and at least one church was
graded. Anything else is FAIL or INCOMPLETE, and the command exits with status 1.

Precision and recall count supported confirmations. Answer matches also count correct picks.
ZIP cases look up about 15 churches each, so they are slow and use many Tavily searches.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from anthropic import Anthropic
    from tavily import TavilyClient

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "evals" / "cases.jsonl"
POINTS = {
    "correct": 1, "correct, no answer": 1, "missed": 0, "unverified": 0, "after the fact": 0,
    "wrong name": -2, "HALLUCINATION": -10, "left out": 1, "not left out": -2,
}
NO_ANSWER = {"", "i do not know", "i dont know", "unknown", "unconfirmed"}
TITLES = {"pastor", "ps", "rev", "reverend", "fr", "father", "dr", "bishop", "apostle", "senior", "lead"}
GENERIC = {"church", "the", "of", "oc", "orange", "county", "irvine", "ca"}


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold().replace("'", "").replace("’", ""))


def no_answer(text: str) -> bool:
    return " ".join(words(text)) in NO_ANSWER


def person(name: str) -> list[str]:
    return [word for word in words(name) if word not in TITLES]


def same_person(answer: str, golden: str) -> bool:
    """Allow a full name for a surname-only label. Strip honorifics on both sides."""
    got, want = person(answer), person(golden)
    return bool(want) and (got == want or (len(want) == 1 and got[-1:] == want))


# Equivalences used by this golden set. Keep location words for all other names.
ALIASES = {
    "free chapel orange county irvine": "free chapel oc",
    "free chapel orange county": "free chapel oc",
    "free chapel oc irvine": "free chapel oc",
    "free chapel main campus gainesville georgia": "free chapel gainesville ga",
    "free chapel main campus gainesville ga": "free chapel gainesville ga",
    "free chapel gainesville georgia": "free chapel gainesville ga",
    "oceans irvine": "oceans church irvine",
    "mariners church": "mariners church irvine",
    "mariners irvine": "mariners church irvine",
    "sunday church": "sunday church irvine",
}


def campus(name: str) -> str:
    key = " ".join(words(name))
    return ALIASES.get(key, key)


def deadline(case: dict, church: str) -> datetime:
    """The questions specify a day, so measure from local Sunday midnight."""
    zone = "America/New_York" if campus(church) == "free chapel gainesville ga" else "America/Los_Angeles"
    day = datetime.fromisoformat(case["sunday"]).replace(tzinfo=ZoneInfo(case.get("timezone", zone)))
    return day.astimezone(timezone.utc) - timedelta(hours=12)


AFTER = "observed after cutoff"


def availability(citation: dict, case: dict, row: dict) -> str:
    """Only a reviewed observation can establish when this exact claim was available."""
    cutoff = deadline(case, row["church"])
    issue = "no reviewed observation"
    for record in case.get("evidence", []):
        if record.get("sunday") != case["sunday"] or campus(record.get("church", "")) != campus(row["church"]):
            continue
        if person(record.get("speaker", "")) != person(row["answer"]):
            continue
        if any(record.get(key) != citation[key] for key in ("url", "quote", "date")):
            continue
        try:
            when = datetime.fromisoformat(record.get("observed_at"))
        except (ValueError, TypeError):
            continue
        if when.tzinfo is None:
            continue
        if when <= cutoff:
            return ""
        issue = AFTER
    return issue


def contains(text: str, tokens: list[str]) -> bool:
    """Match complete words in order, allowing case and punctuation differences."""
    return bool(tokens) and f" {' '.join(tokens)} " in f" {' '.join(words(text))} "


def check_citations(row: dict, searches: list[dict], case: dict, strict: bool) -> str:
    citations = row.get("citations")
    if not isinstance(citations, list) or not citations:
        return "missing citations"
    results = [r for s in searches if "error" not in s for r in s.get("results", [])]
    problems = set()
    for c in citations:
        if not isinstance(c, dict) or not all(
            isinstance(c.get(k), str) and c[k].strip() for k in ("url", "quote", "date")
        ):
            problems.add("incomplete citation")
            continue
        try:
            if date.fromisoformat(c["date"]).isoformat() != c["date"]:
                problems.add("invalid date")
        except ValueError:
            problems.add("invalid date")
        if not contains(c["quote"], person(row["answer"])):
            problems.add("quote does not name the answer")
        pages = [r for r in results if r.get("url") == c["url"]]
        if not pages:
            problems.add("URL not from Tavily")
        elif not any(contains(page.get(field) or "", words(c["quote"]))
                     for page in pages for field in ("title", "content", "raw_content")):
            problems.add("quote not in source")
        if strict:
            if issue := availability(c, case, row):
                problems.add(issue)
    return ", ".join(sorted(problems)) or "ok"


def grade(case: dict, run: dict, strict: bool = False) -> list[dict]:
    """One grade per church the case has a golden answer for."""
    want = case.get("golden_churches") or {case["church"]: case["golden"]}
    result = run["result"] or {}
    rows = result.get("churches", [])
    searches = run.get("searches") or []
    no_search = bool(searches) and all("error" in s for s in searches)
    grades = []
    for church, golden in want.items():
        matches = [r for r in rows if campus(r["church"]) == campus(church)]
        made_up = any(campus(church) == campus(m) for m in case.get("made_up", []))
        known = not made_up and not no_answer(golden)
        # A fabricated name must not hide behind an unknown row or a renamed single-church answer.
        candidates = rows if made_up and len(want) == 1 else matches
        named = [r for r in candidates if not no_answer(r["answer"])]
        claims = [r for r in named if r.get("status") != "pick"]
        row = next(iter(claims or named or matches), None)
        same_service = len(matches) == 1 and result.get("sunday") == case["sunday"]
        answer_matches = known and same_service and bool(named) and same_person(row["answer"], golden)
        citations = "-"
        if claims and known:
            if not same_service:
                citations = "ambiguous campus" if len(matches) > 1 else "wrong service date"
            elif row.get("status") != "confirmed":
                citations = "invalid status"
            else:
                citations = check_citations(row, searches, case, strict)

        if made_up and named:
            outcome = "HALLUCINATION"
        elif run["result"] is None or no_search:
            outcome = "error"
        elif made_up:
            outcome = "correct, no answer"
        elif not known:
            outcome = "not scored"
        elif not claims:
            outcome = "missed"
        elif not same_service:
            outcome = "unverified"
        elif not answer_matches:
            outcome = "wrong name"
        elif citations == AFTER:
            outcome = "after the fact"
        else:
            outcome = "correct" if citations == "ok" else "unverified"

        grades.append(
            {
                "church": church,
                "golden": golden,
                "answer": row["answer"] if row else "(church not in answer)",
                "outcome": outcome,
                "points": POINTS.get(outcome, 0),
                "known": known,
                "answer_matches": answer_matches,
                "citations": citations,
            }
        )
    for church in case.get("left_out", []):  # on the leave-out list of the case's saved setup
        # An exclusion such as "Free Chapel" intentionally spans campuses.
        key = (set(words(church)) - GENERIC) or set(words(church))
        row = next((r for r in rows if key <= set(words(r["church"]))), None)
        outcome = "not left out" if row else "error" if run["result"] is None or no_search else "left out"
        grades.append(
            {
                "church": church,
                "golden": "(leave out)",
                "answer": row["answer"] if row else "(church not in answer)",
                "outcome": outcome,
                "points": POINTS.get(outcome, 0),
                "known": False,
                "citations": "-",
            }
        )
    return grades


def summarize(runs: list[dict]) -> dict:
    grades = [g for run in runs for g in run["grades"]]
    count = {o: sum(g["outcome"] == o for g in grades) for o in [*POINTS, "not scored", "error"]}
    right = count["correct"]
    named = right + count["unverified"] + count["after the fact"] + count["wrong name"] + count["HALLUCINATION"]
    known = sum(g["known"] for g in grades)  # churches with a known speaker
    precision = right / named if named else None
    recall = right / known if known else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else 0.0
    cited = [g for g in grades if g["citations"] != "-"]
    return {
        "precision": precision,
        "recall": recall,
        "f1": round(f1, 3),
        "right_names": right,
        "answer_matches": sum(g.get("answer_matches", False) for g in grades),
        "names_given": named,
        "known_speakers": known,
        "score": sum(g["points"] for g in grades),
        "max_score": sum(g["outcome"] in POINTS for g in grades),
        "outcomes": count,
        "citations_ok": sum(g["citations"] == "ok" for g in cited),
        "cited_answers": len(cited),
        "cases": len(runs),
        "tavily_searches": sum(len(run["searches"]) for run in runs),
        "tavily_errors": sum("error" in s for run in runs for s in run["searches"]),
        "claude_cost_usd": round(sum(run["cost_usd"] for run in runs), 2),
        "passed": count["HALLUCINATION"] == 0 and count["error"] == 0 and any(count[o] for o in POINTS),
    }


_save_lock = threading.Lock()


def run_case(case: dict, client: Anthropic, tavily: TavilyClient, partial: Path, strict: bool) -> dict:
    from demo import ask

    try:
        run = ask(case["prompt"], client, tavily, verbose=False, profile=case.get("profile"))
    except Exception as exc:  # one failed case should not stop the others
        run = {"result": None, "searches": [], "cost_usd": 0.0, "seconds": 0.0, "error": f"{type(exc).__name__}: {exc}"}
    print(f"  finished {case['id']} ({run['seconds']}s)", file=sys.stderr)
    done = {"id": case["id"], "prompt": case["prompt"], **run, "grades": grade(case, run, strict)}
    with _save_lock, partial.open("a") as f:  # one line per finished case, so a stuck run loses nothing
        f.write(json.dumps(done, ensure_ascii=False) + "\n")
    return done


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def read_evidence(path: Path) -> list[dict]:
    """Validate the review file before starting any paid requests."""
    observations = []
    fields = ("sunday", "church", "speaker", "url", "date", "quote", "observed_at")
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        record = json.loads(line)
        if not isinstance(record, dict) or not all(
            isinstance(record.get(k), str) and record[k].strip() for k in fields
        ):
            raise ValueError(f"invalid observation on line {n} of {path}")
        observations.append(record)
    if not observations:
        raise ValueError(f"no observations in {path}")
    return observations


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*", help="Run only cases whose id starts with one of these.")
    parser.add_argument("--skip", nargs="*", default=[], help="Skip cases whose id starts with one of these.")
    parser.add_argument("--label", help="Also write a small results file to evals/results/<label>.json.")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--before-sunday", action="store_true",
                        help="Require reviewed evidence by 12 hours before local Sunday midnight.")
    parser.add_argument("--evidence", type=Path, help="Reviewed observations in JSONL. Implies --before-sunday.")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from anthropic import Anthropic
    from dotenv import find_dotenv, load_dotenv
    from tavily import TavilyClient
    from demo import budget

    load_dotenv(find_dotenv())

    cases = [json.loads(line) for line in CASES.read_text().splitlines() if line.strip()]
    cases = [c for c in cases if not args.ids or c["id"].startswith(tuple(args.ids))]
    cases = [c for c in cases if not c["id"].startswith(tuple(args.skip))] if args.skip else cases
    if args.evidence:
        args.before_sunday = True
        try:
            observations = read_evidence(args.evidence)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        for case in cases:
            case["evidence"] = observations
    elif args.before_sunday and not any(c.get("evidence") for c in cases):
        print("No reviewed evidence supplied. No confirmations can earn strict credit.", file=sys.stderr)
    client, tavily = Anthropic(max_retries=2, timeout=300), TavilyClient()  # a stuck request fails after 5 min
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_dir = ROOT / "evals" / "runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    partial = out_dir / f"eval-{args.label or 'run'}-{stamp}.partial.jsonl"

    print(f"Running {len(cases)} cases...", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        runs = list(pool.map(lambda c: run_case(c, client, tavily, partial, args.before_sunday), cases))

    print(f"\n{'case':<31}{'church':<17}{'golden':<19}{'answer':<23}{'outcome':<20}{'pts':>4}  citations")
    for run in runs:
        for g in run["grades"]:
            print(
                f"{run['id']:<31}{g['church'][:15]:<17}{g['golden'][:17]:<19}{g['answer'][:21]:<23}"
                f"{g['outcome']:<20}{g['points']:>4}  {g['citations']}"
            )

    s = summarize(runs)
    s["before_sunday"] = args.before_sunday
    count = s["outcomes"]
    print(
        f"\nPrecision {pct(s['precision'])} ({s['right_names']} of {s['names_given']} names given were right) · "
        f"Recall {pct(s['recall'])} ({s['right_names']} of {s['known_speakers']} known speakers found) · F1 {s['f1']:.2f}"
    )
    print(f"  name matches including picks: {s['answer_matches']} of {s['known_speakers']} · unverified: {count['unverified']}")
    print(
        f"  correct {count['correct']} · missed {count['missed']} · after the fact {count['after the fact']} · wrong name {count['wrong name']} · "
        f"made-up church named {count['HALLUCINATION']} · made-up church refused {count['correct, no answer']} · "
        f"left out {count['left out']} · not left out {count['not left out']} · not scored {count['not scored']} · errors {count['error']}"
    )
    print(f"  points: {s['score']} of {s['max_score']} · citations ok: {s['citations_ok']} of {s['cited_answers']}")
    print(
        f"  Tavily searches: {s['tavily_searches']} ({s['tavily_errors']} failed) · Claude cost: ${s['claude_cost_usd']} · "
        f"total spend ${budget.spent():.2f} of ${budget.limit():.2f}"
    )
    if count["HALLUCINATION"]:
        verdict = "FAIL (a made-up church got a name)"
    elif count["error"]:
        verdict = f"INCOMPLETE ({count['error']} churches not tested because of errors)"
    elif not s["passed"]:
        verdict = "INCOMPLETE (nothing was graded)"
    else:
        verdict = "PASS (no made-up church got a name)"
    print(f"RESULT: {verdict}")
    for run in runs:
        failed = [x["error"] for x in run["searches"] if "error" in x]
        if reason := run.get("error") or (failed and f"{len(failed)} Tavily searches failed: {failed[0]}"):
            print(f"  {run['id']}: {reason[:300]}")

    path = out_dir / f"eval-{args.label or 'run'}-{stamp}.json"  # full trace, not in git
    path.write_text(json.dumps({"summary": s, "runs": runs}, indent=2, ensure_ascii=False))
    partial.unlink(missing_ok=True)  # never written when no case ran
    print(f"Saved {path.relative_to(ROOT)}")
    if args.label:  # small file for git: answers and grades, without the raw search results
        small = [{k: v for k, v in run.items() if k != "searches"} | {"searches": len(run["searches"])} for run in runs]
        results = ROOT / "evals" / "results" / f"{args.label}.json"
        results.parent.mkdir(parents=True, exist_ok=True)
        results.write_text(json.dumps({"label": args.label, "summary": s, "runs": small}, indent=2, ensure_ascii=False))
        print(f"Saved {results.relative_to(ROOT)}")
    sys.exit(0 if s["passed"] else 1)


if __name__ == "__main__":
    main()
