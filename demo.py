"""Who is my pastor this Sunday? Claude + Tavily search, using the plugin's skill.

    uv run demo.py setup                       # asks ZIP, favorite churches, churches to leave out; ends with a sample run
    uv run demo.py setup --zip 92657           # the same, without the questions
    uv run demo.py setup --exclude "Free Chapel"   # change one part of a saved setup
    uv run demo.py                             # this Sunday, for the saved setup
    uv run demo.py "Free Chapel OC, Irvine"    # named churches, no setup needed
    uv run demo.py --prompt "Who is preaching at churches in 92657 this Sunday?"

The setup is saved in ~/.who-is-my-pastor.json (override with --profile PATH).
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from anthropic import Anthropic
from dotenv import find_dotenv, load_dotenv
from rich.console import Console
from rich.markup import escape
from tavily import TavilyClient

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "quickstart"))
import budget  # noqa: E402

SKILLS = ROOT / "plugins" / "who-is-my-pastor" / "skills"
PROFILE = Path.home() / ".who-is-my-pastor.json"
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 10
NO_ANSWER = "I do not know"
NOT_A_NAME = {"", "i do not know", "i dont know", "unknown", "unconfirmed"}
console = Console(highlight=False)

SEARCH_TOOL = {
    "name": "tavily_search",
    "description": "Search the live web. Returns titles, URLs and snippets.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "include_domains": {"type": "array", "items": {"type": "string"}},
            "start_date": {"type": "string", "description": "YYYY-MM-DD"},
            "time_range": {"type": "string", "enum": ["day", "week", "month", "year"]},
            "max_results": {"type": "integer"},
        },
        "required": ["query"],
    },
}

CITATION = {
    "type": "object",
    "properties": {
        "url": {"type": "string"},
        "date": {"type": "string"},
        "source": {"type": "string"},
        "quote": {"type": "string"},
    },
    "required": ["url", "date", "source", "quote"],
    "additionalProperties": False,
}
SCHEMA = {
    "type": "object",
    "properties": {
        "sunday": {"type": "string"},
        "churches": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {  # the skill's JSON form: a confirmed name or a labeled pick
                    "church": {"type": "string"},
                    "status": {"type": "string", "enum": ["confirmed", "pick"]},
                    "answer": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["strong", "likely", "unknown"]},
                    "reason": {"type": "string"},
                    "citations": {"type": "array", "items": CITATION},
                },
                "required": ["church", "status", "answer", "confidence", "reason", "citations"],
                "additionalProperties": False,
            },
        },
        "note": {"type": "string"},
    },
    "required": ["sunday", "churches", "note"],
    "additionalProperties": False,
}
NEARBY_SCHEMA = {
    "type": "object",
    "properties": {
        "cities": {"type": "array", "items": {"type": "string"}},
        "nearby": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["cities", "nearby"],
    "additionalProperties": False,
}


# --- the skill, run through the API -------------------------------------------------------------


def skill_text(profile: dict | None = None, skill: str = "who-is-my-pastor") -> str:
    """A skill's body, followed by the saved setup (the API loop has no file tool to read it with)."""
    body = (SKILLS / skill / "SKILL.md").read_text().split("---", 2)[-1].strip()
    saved = json.dumps(profile) if profile else "none saved yet"
    return f"{body}\n\n## Who Is My Pastor settings\n\n{saved}"


def ask(
    question: str,
    client: Anthropic,
    tavily: TavilyClient,
    verbose: bool = True,
    profile: dict | None = None,
    schema: dict = SCHEMA,
    skill: str = "who-is-my-pastor",
) -> dict:
    """Run a skill on one question. Returns the answer and every Tavily search it made."""
    system = f"Today is {time.strftime('%A, %Y-%m-%d')}.\n\n{skill_text(profile, skill)}\n\nThis request asks for JSON."
    messages: list = [{"role": "user", "content": question}]
    searches, cost, text, started = [], 0.0, "", time.time()

    def search(call) -> tuple[dict, dict]:
        if verbose:
            print(f"  searching: {call.input['query']}", file=sys.stderr)
        try:
            out = tavily.search(**{"search_depth": "advanced", "chunks_per_source": 3, **call.input, "timeout": 20})
            return (
                {"input": call.input, "results": out.get("results", [])},
                {"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(out)},
            )
        except Exception as exc:  # tell Claude the search failed; it can retry or say it does not know
            return (
                {"input": call.input, "results": [], "error": str(exc)},
                {"type": "tool_result", "tool_use_id": call.id, "content": str(exc), "is_error": True},
            )

    for turn in range(MAX_TURNS):
        budget.check()
        response = client.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=system,
            tools=[SEARCH_TOOL],
            messages=messages,
            output_config={"format": {"type": "json_schema", "schema": schema}},
            # last turn: answer with what was found instead of searching again and losing it all
            **({"tool_choice": {"type": "none"}} if turn == MAX_TURNS - 1 else {}),
        )
        cost += budget.record(MODEL, response.usage)
        messages.append({"role": "assistant", "content": response.content})
        calls = [b for b in response.content if b.type == "tool_use"]
        if not calls:
            text = "".join(b.text for b in response.content if b.type == "text")
            break
        with ThreadPoolExecutor(max_workers=min(len(calls), 16)) as pool:  # one turn's searches run side by side
            done = list(pool.map(search, calls))
        searches.extend(record for record, _ in done)
        messages.append({"role": "user", "content": [result for _, result in done]})

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        result = None  # ran out of turns, or the reply was cut off
    return {
        "result": result,
        "searches": searches,
        "cost_usd": round(cost, 4),
        "seconds": round(time.time() - started, 1),
    }


# --- setup: ZIP, favorites, churches to leave out -----------------------------------------------

SMALL_WORDS = {"the", "of", "at", "in", "and", "church"}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))


def confirmed(row: dict) -> bool:
    """Only a confirmed answer with a dated source counts as a name; picks and 'unknown' do not."""
    return (
        row.get("status", "confirmed") == "confirmed"
        and bool(row.get("citations"))
        and " ".join(_words(row.get("answer", ""))) not in NOT_A_NAME
    )


def same_church(wanted: str, church: str) -> bool:
    """Loose name match: 'Free Chapel' and 'Free Chapel OC' both match 'Free Chapel Orange County, Irvine'.

    'Newport Church' does not match 'Newport Coast Lighthouse': a single word only matches on its own when it
    is not just the name of the church's city.
    """
    name, _, city = church.partition(",")
    full_have, full_want = _words(name), _words(wanted.partition(",")[0])
    have = [w for w in full_have if w not in SMALL_WORDS]
    want = [w for w in full_want if w not in SMALL_WORDS]
    if not want or not have:
        return _words(wanted) == _words(church)

    def initials(words: list[str]) -> set[str]:  # 'oc' stands for 'orange county'
        return {"".join(w[0] for w in words[i:j]) for i in range(len(words)) for j in range(i + 2, len(words) + 1)}

    want = [w for w in want if w not in initials(full_have)]
    have = [w for w in have if w not in initials(full_want)]
    if not want or not have:
        return False
    if set(want) == set(have):
        return True
    if not set(want) <= set(have) and not set(have) <= set(want):
        return False
    shared = set(want) & set(have)
    return len(shared) > 1 or not shared <= set(_words(city))


def split_names(text: str | None) -> list[str]:
    return [part.strip() for part in re.split(r"[;\n]", text or "") if part.strip()]


def load_profile(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def churches_to_check(profile: dict) -> list[str]:
    """Favorites first, then nearby churches, without duplicates and without anything on the leave-out list."""
    picked: list[str] = []
    for church in [*profile.get("favorites", []), *profile.get("nearby", [])]:
        if any(same_church(out, church) for out in profile.get("exclude", [])):
            continue
        if not any(same_church(church, seen) or same_church(seen, church) for seen in picked):
            picked.append(church)
    return picked


def coming_sunday(today: datetime.date | None = None) -> datetime.date:
    today = today or datetime.date.today()
    return today + datetime.timedelta(days=(6 - today.weekday()) % 7)


def find_nearby(profile: dict, client: Anthropic, tavily: TavilyClient) -> list[str]:
    skip = [*profile.get("favorites", []), *profile.get("exclude", [])]
    question = (
        f"Do step 2 only, for ZIP code {profile['zip']}: find the churches near it. "
        f"Leave out: {'; '.join(skip) or 'nothing'}. "
        'Return JSON: {"cities": [the cities you searched], "nearby": ["Church name, City", ...]}.'
    )
    run = ask(question, client, tavily, verbose=False, schema=NEARBY_SCHEMA, skill="setup")
    nearby = (run["result"] or {}).get("nearby", [])
    errors = [s["error"] for s in run["searches"] if s.get("error")]
    if errors and not nearby:  # a failed search is not "no churches here"
        sys.exit(f"Could not search for churches near {profile['zip']}: {errors[0][:200]}")
    return nearby


def this_sunday(profile: dict, client: Anthropic, tavily: TavilyClient, sunday: datetime.date | None = None) -> dict:
    """Look up every church of the setup at the same time, one small question per church."""
    sunday = sunday or coming_sunday()
    day = f"{sunday:%A, %B} {sunday.day}, {sunday.year}"
    churches = churches_to_check(profile)
    rows: dict[str, dict] = {}
    failed: dict[str, str] = {}
    cost = 0.0
    searches = 0
    started = time.time()
    with ThreadPoolExecutor(max_workers=max(1, min(len(churches), 16))) as pool:
        jobs = {
            pool.submit(ask, f"Who is preaching at {church} on {day}?", client, tavily, False): church
            for church in churches
        }
        for job in as_completed(jobs):
            church = jobs[job]
            try:
                run = job.result()
            except Exception as exc:  # one failed church must not sink the others
                run = {"result": None, "searches": [], "cost_usd": 0.0, "error": str(exc)}
            found = (run["result"] or {}).get("churches") or [{}]
            row = {"church": church, "answer": found[0].get("answer", NO_ANSWER), "citations": found[0].get("citations", [])}
            if not confirmed(found[0]):
                row["answer"], row["citations"] = NO_ANSWER, []  # a name is only shown with a dated source
            rows[church] = row
            cost += run["cost_usd"]
            searches += len(run["searches"])
            errors = [s["error"] for s in run["searches"] if s.get("error")]
            if run.get("error") or run["result"] is None or (errors and row["answer"] == NO_ANSWER):
                failed[church] = run.get("error") or (errors[0] if errors else "no answer came back")
                console.print(f"  [red]![/] {escape(church)}: could not be checked")
                continue
            mark = "[green]✓[/]" if row["answer"] != NO_ANSWER else "[dim]·[/]"
            console.print(f"  {mark} {escape(church)}: {escape(row['answer'])}")
    return {
        "sunday": str(sunday),
        "churches": [rows[c] for c in churches if c not in failed],
        "failed": failed,
        "note": "",
        "cost_usd": round(cost, 2),
        "searches": searches,
        "seconds": round(time.time() - started),
    }


def show(result: dict, profile: dict | None = None) -> None:
    try:
        sunday = datetime.date.fromisoformat(result["sunday"])
        day = f"{sunday:%A, %B} {sunday.day}, {sunday.year}"
    except ValueError:  # free-form answers carry whatever date text the model wrote
        day = result["sunday"]
    where = f" · ZIP {profile['zip']}" if profile and profile.get("zip") else ""
    console.print(f"\n[bold]{escape(day)}{where}[/]\n")
    named = [r for r in result["churches"] if confirmed(r)]
    for row in named:
        console.print(f"[bold]{escape(row['church'])}: [green]{escape(row['answer'])}[/][/]")
        for c in row["citations"]:
            console.print(f'   "{escape(c["quote"])}"')
            console.print(f"   {escape(c['source'])}, dated {escape(c['date'])}")
            console.print(f"   [blue]{escape(c['url'])}[/]", soft_wrap=True)
        console.print()
    unknown = [r["church"] for r in result["churches"] if r not in named]
    if unknown:
        console.print(f"[dim]No speaker announced yet:[/] {escape('; '.join(unknown))}")
    if result.get("failed"):
        why = sorted(set(result["failed"].values()))[0]
        console.print(f"[red]Could not be checked:[/] {escape('; '.join(result['failed']))}")
        console.print(f"[red]   {escape(why[:200])}[/]")
    if profile and profile.get("exclude"):
        console.print(f"[dim]Left out:[/] {escape('; '.join(profile['exclude']))}")
    if "seconds" in result:
        console.print(
            f"[dim]{len(result['churches']) + len(result['failed'])} churches · {result['searches']} Tavily searches · "
            f"{result['seconds']} seconds[/]"
        )
    if result.get("note"):
        console.print(f"[dim]{escape(result['note'])}[/]")


def save_run(result: dict) -> None:
    out_dir = ROOT / "evals" / "runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"demo-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(result, indent=2))


def setup(args: argparse.Namespace, client: Anthropic, tavily: TavilyClient) -> None:
    old = load_profile(args.profile) or {}
    profile = {"zip": old.get("zip", ""), "favorites": old.get("favorites", []), "exclude": old.get("exclude", [])}
    if args.zip is None and args.favorites is None and args.exclude is None:  # no flags: ask the three questions

        def hint(value: str) -> str:
            return f" [{value}]" if value else ""

        profile["zip"] = console.input(f"ZIP code{hint(profile['zip'])}: ").strip() or profile["zip"]
        answer = console.input(
            f"Favorite churches, separated by ; (optional){hint('; '.join(profile['favorites']))}: "
        ).strip()
        profile["favorites"] = split_names(answer) if answer else profile["favorites"]
        answer = console.input(
            f"Churches to leave out, separated by ; (optional){hint('; '.join(profile['exclude']))}: "
        ).strip()
        profile["exclude"] = split_names(answer) if answer else profile["exclude"]
    else:
        profile["zip"] = args.zip or profile["zip"]
        profile["favorites"] = split_names(args.favorites) if args.favorites is not None else profile["favorites"]
        profile["exclude"] = split_names(args.exclude) if args.exclude is not None else profile["exclude"]
    if not re.fullmatch(r"\d{5}", profile["zip"]):
        sys.exit("A 5-digit ZIP code is needed. Try: uv run demo.py setup --zip 92657")

    # a church taken off the leave-out list was never searched for or was dropped from nearby: look again
    unexcluded = [c for c in old.get("exclude", []) if c not in profile["exclude"]]
    if old.get("nearby") and old.get("zip") == profile["zip"] and not args.refresh and not unexcluded:
        profile["nearby"] = old["nearby"]  # same ZIP: keep the churches already found
    else:
        with console.status(f"Finding churches near {profile['zip']}..."):
            profile["nearby"] = find_nearby(profile, client, tavily)
    profile["nearby"] = [c for c in profile["nearby"] if c in churches_to_check({**profile, "favorites": []})]
    args.profile.write_text(json.dumps(profile, indent=2) + "\n")

    console.print(f"\n[bold]Setup saved[/] to {args.profile}")
    console.print(f"  ZIP: {profile['zip']}")
    console.print(f"  Favorites: {escape('; '.join(profile['favorites']) or 'none')}")
    console.print(f"  Left out: {escape('; '.join(profile['exclude']) or 'none')}")
    console.print(f"  Nearby: {escape('; '.join(profile['nearby']) or 'none found')}")
    console.print("\n[bold]Sample run: who is preaching this Sunday?[/]")
    result = this_sunday(profile, client, tavily)
    show(result, profile)
    save_run(result)
    console.print("\nAsk again any time with: [bold]uv run demo.py[/]")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("churches", nargs="*", help='"setup", or church names such as "Free Chapel OC, Irvine".')
    parser.add_argument("--prompt", help="Ask a free-form question instead.")
    parser.add_argument("--zip", help="setup: ZIP code.")
    parser.add_argument("--favorites", help='setup: favorite churches, separated by ";".')
    parser.add_argument("--exclude", help='setup: churches to leave out, separated by ";".')
    parser.add_argument("--refresh", action="store_true", help="setup: look for nearby churches again.")
    parser.add_argument("--profile", type=Path, default=PROFILE, help="Where the setup is saved.")
    args = parser.parse_args()
    load_dotenv(find_dotenv())
    missing = [key for key in ("ANTHROPIC_API_KEY", "TAVILY_API_KEY") if not os.getenv(key)]
    if missing:
        sys.exit(f"Missing in .env: {', '.join(missing)}")
    client, tavily = Anthropic(max_retries=2, timeout=120), TavilyClient()

    if args.churches[:1] == ["setup"]:
        setup(args, client, tavily)
        return

    profile = None
    if args.prompt or args.churches:
        question = args.prompt or "Who is preaching this coming Sunday at: " + "; ".join(args.churches) + "?"
        saved = load_profile(args.profile)  # the skill still applies the saved leave-out list
        result = ask(question, client, tavily, profile=saved)["result"]
        if result is None:
            sys.exit("No answer came back. Try again.")
    else:
        profile = load_profile(args.profile)
        if not profile:
            sys.exit("No setup saved yet. Start with: uv run demo.py setup")
        console.print(f"Checking {len(churches_to_check(profile))} churches for this Sunday...")
        result = this_sunday(profile, client, tavily)
    show(result, profile)
    save_run(result)


if __name__ == "__main__":
    main()
