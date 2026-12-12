"""Who is my pastor this Sunday? Claude + Tavily search, using the plugin's skill.

    uv run demo.py "Free Chapel OC, Irvine"
    uv run demo.py "Free Chapel OC, Irvine" "St. Mark Presbyterian, Newport Beach"
    uv run demo.py --prompt "Who is preaching at churches in 92657 this Sunday?"
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from anthropic import Anthropic
from dotenv import find_dotenv, load_dotenv
from tavily import TavilyClient

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "quickstart"))
import budget  # noqa: E402

SKILL = ROOT / "plugins" / "who-is-my-pastor" / "skills" / "who-is-my-pastor" / "SKILL.md"
MODEL = "claude-sonnet-5-5"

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
                "properties": {
                    "church": {"type": "string"},
                    "answer": {"type": "string"},
                    "citations": {"type": "array", "items": CITATION},
                },
                "required": ["church", "answer", "citations"],
                "additionalProperties": False,
            },
        },
        "note": {"type": "string"},
    },
    "required": ["sunday", "churches", "note"],
    "additionalProperties": False,
}


def ask(question: str, client: Anthropic, tavily: TavilyClient, verbose: bool = True) -> dict:
    """Run the skill on one question. Returns the answer and every Tavily search it made."""
    skill = SKILL.read_text().split("---", 2)[-1].strip()
    system = f"Today is {time.strftime('%A, %Y-%m-%d')}.\n\n{skill}"
    messages: list = [{"role": "user", "content": question}]
    searches, cost, text, started = [], 0.0, "", time.time()

    for _ in range(10):
        budget.check()
        response = client.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=system,
            tools=[SEARCH_TOOL],
            messages=messages,
            output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
        )
        cost += budget.record(MODEL, response.usage)
        messages.append({"role": "assistant", "content": response.content})
        calls = [b for b in response.content if b.type == "tool_use"]
        if not calls:
            text = "".join(b.text for b in response.content if b.type == "text")
            break
        results = []
        for call in calls:
            if verbose:
                print(f"  searching: {call.input['query']}", file=sys.stderr)
            try:
                out = tavily.search(**{"search_depth": "advanced", "chunks_per_source": 3, **call.input})
                searches.append({"input": call.input, "results": out.get("results", [])})
                results.append({"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(out)})
            except Exception as exc:
                searches.append({"input": call.input, "results": [], "error": str(exc)})
                results.append(
                    {"type": "tool_result", "tool_use_id": call.id, "content": str(exc), "is_error": True}
                )
        messages.append({"role": "user", "content": results})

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


def main() -> None:
    args = sys.argv[1:] or ["Free Chapel OC, Irvine"]
    load_dotenv(find_dotenv())
    if args[0] == "--prompt":  # ask a free-form question, e.g. a ZIP code
        question = args[1]
    else:
        question = "Who is preaching this coming Sunday at: " + "; ".join(args) + "?"

    result = ask(question, Anthropic(), TavilyClient())["result"]
    if result is None:
        sys.exit("No answer came back. Try again.")
    print(f"\nSunday {result['sunday']}\n")
    for row in result["churches"]:
        print(f"{row['church']}: {row['answer']}")
        for c in row["citations"]:
            print(f"   {c['date']}  {c['source']}\n   \"{c['quote']}\"\n   {c['url']}")
        print()
    out_dir = ROOT / "evals" / "runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"demo-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
