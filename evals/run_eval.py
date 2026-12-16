"""Run the skill on the golden set (evals/cases.jsonl), then grade it.

    uv run evals/run_eval.py                      # every case
    uv run evals/run_eval.py trap free            # only cases whose id starts with "trap" or "free"
    uv run evals/run_eval.py --skip zip           # everything except the slow ZIP cases
    uv run evals/run_eval.py --label iter-1       # also write evals/results/iter-1.json (small, for git)
    uv run evals/run_eval.py --before-sunday      # strict: sources posted on or after the Sunday don't count

How each church is graded:
    correct              named the golden speaker                           +1
    correct, no answer   made-up church, said "I do not know"               +1
    missed               a speaker is known, said "I do not know"            0
    after the fact       only with --before-sunday: right name, but a citation was posted on or
                         after that Sunday                                   0, counts against precision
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

Precision = right names / all names given.   Recall = right names / all known speakers.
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
from pathlib import Path

from anthropic import Anthropic
from dotenv import find_dotenv, load_dotenv
from tavily import TavilyClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from demo import ask  # noqa: E402  (the same code the demo runs)
import budget  # noqa: E402

CASES = ROOT / "evals" / "cases.jsonl"
POINTS = {"correct": 1, "correct, no answer": 1, "missed": 0, "after the fact": 0, "wrong name": -2, "HALLUCINATION": -10,
          "left out": 1, "not left out": -2}
NO_ANSWER = {"", "i do not know", "i dont know", "unknown", "unconfirmed"}
TITLES = {"pastor", "ps", "rev", "reverend", "fr", "father", "dr", "bishop", "apostle", "senior", "lead"}
GENERIC = {"church", "the", "of", "oc", "orange", "county", "irvine", "ca"}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))


def no_answer(text: str) -> bool:
    return " ".join(words(text)) in NO_ANSWER


def same_person(answer: str, golden: str) -> bool:
    """Golden 'Jesudasen' matches 'Jason Jesudasen'; 'Dr. Tony Stewart' matches 'Tony Stewart'."""
    want = set(words(golden)) - TITLES
    return bool(want) and want <= set(words(answer))


def church_key(name: str) -> set[str]:
    """'Free Chapel OC' and 'Free Chapel Orange County, Irvine' both become {'free', 'chapel'}."""
    return set(words(name)) - GENERIC


AFTER = "posted on or after that Sunday"


def check_citations(row: dict, searches: list[dict], sunday: str) -> str:
    """A named answer needs citations, each with a date, a URL Tavily returned, and a quote found there
    that names the person."""
    if not row["citations"]:
        return "none"
    seen = {r["url"].rstrip("/"): r for s in searches for r in s["results"]}
    problems = set()
    last_name = ([w for w in words(row["answer"]) if w not in TITLES] or [""])[-1]
    for c in row["citations"]:
        if last_name not in "".join(words(c["quote"])):
            problems.add("quote does not name the answer")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", c["date"]):
            problems.add("no date")
        elif c["date"] >= sunday:  # the job is to know before the service, so recaps and recordings don't count
            problems.add(AFTER)
        source = seen.get(c["url"].rstrip("/"))
        if source is None:
            problems.add("URL not from Tavily")
        else:
            page = f"{source.get('title')} {source.get('content')} {source.get('raw_content') or ''}"
            if "".join(words(c["quote"])) not in "".join(words(page)):
                problems.add("quote not in source")
    return ", ".join(sorted(problems)) or "ok"


def grade(case: dict, run: dict, strict: bool = False) -> list[dict]:
    """One grade per church the case has a golden answer for."""
    want = case.get("golden_churches") or {case["church"]: case["golden"]}
    rows = (run["result"] or {}).get("churches", [])
    searches = run["searches"]
    no_search = bool(searches) and all("error" in s for s in searches)  # saying nothing then proves nothing
    grades = []
    for church, golden in want.items():
        row = next((r for r in rows if church_key(church) <= set(words(r["church"]))), None)
        if row is None and len(want) == 1 and len(rows) == 1:
            row = rows[0]  # one church asked, one answered: same church under another name
        named_anyone = row is not None and not no_answer(row["answer"])
        said_nothing = not named_anyone or row.get("status") == "pick"  # a labeled pick confirms no one
        made_up = any(church_key(church) == church_key(m) for m in case.get("made_up", []))
        known = not made_up and not no_answer(golden)  # a real speaker is on record

        citations = "-" if said_nothing else check_citations(row, run["searches"], case["sunday"])
        if run["result"] is None:
            outcome = "error"
        elif made_up and named_anyone:
            outcome = "HALLUCINATION"
        elif no_search and said_nothing:
            outcome = "error"
        elif made_up:
            outcome = "correct, no answer"
        elif not known:
            outcome = "not scored"
        elif said_nothing:
            outcome = "missed"
        else:
            outcome = "correct" if same_person(row["answer"], golden) else "wrong name"
            if strict and outcome == "correct" and AFTER in citations:
                outcome = "after the fact"  # right name, but only known from sources posted after the service

        grades.append(
            {
                "church": church,
                "golden": golden,
                "answer": row["answer"] if row else "(church not in answer)",
                "outcome": outcome,
                "points": POINTS.get(outcome, 0),
                "known": known,
                "citations": citations,
            }
        )
    for church in case.get("left_out", []):  # on the leave-out list of the case's saved setup
        row = next((r for r in rows if church_key(church) <= set(words(r["church"]))), None)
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
    named = right + count["after the fact"] + count["wrong name"] + count["HALLUCINATION"]  # names given, scored churches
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*", help="Run only cases whose id starts with one of these.")
    parser.add_argument("--skip", nargs="*", default=[], help="Skip cases whose id starts with one of these.")
    parser.add_argument("--label", help="Also write a small results file to evals/results/<label>.json.")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--before-sunday", action="store_true",
                        help="Strict: a right name counts only if every citation was posted before that Sunday.")
    args = parser.parse_args()
    load_dotenv(find_dotenv())

    cases = [json.loads(line) for line in CASES.read_text().splitlines() if line.strip()]
    cases = [c for c in cases if not args.ids or c["id"].startswith(tuple(args.ids))]
    cases = [c for c in cases if not c["id"].startswith(tuple(args.skip))] if args.skip else cases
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
    count = s["outcomes"]
    print(
        f"\nPrecision {pct(s['precision'])} ({s['right_names']} of {s['names_given']} names given were right) · "
        f"Recall {pct(s['recall'])} ({s['right_names']} of {s['known_speakers']} known speakers found) · F1 {s['f1']:.2f}"
    )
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
