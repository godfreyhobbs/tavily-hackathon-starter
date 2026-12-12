"""Tavily-only test of search variants (no Claude): which search finds the golden speaker?

For every golden church-Sunday with a known speaker, run each variant and check the results:
    D = a result names the speaker and shows that Sunday's date (usable as a dated citation)
    n = a result names the speaker, but without the date
    . = the speaker is not in the results

    uv run evals/tavily_probe.py              # speaker search variants
    uv run evals/tavily_probe.py --discovery  # which search finds the churches near 92657
"""

from __future__ import annotations

import datetime
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from tavily import TavilyClient

ROOT = Path(__file__).resolve().parent.parent
SOCIAL = ["facebook.com", "instagram.com", "youtube.com"]
SITES = {"free chapel": "freechapel.org", "mariners": "marinerschurch.org", "oceans": "oceanschurch.com"}
TITLES = {"pastor", "dr", "dr.", "rev", "rev."}
NOT_KNOWN = {"unknown", "unconfirmed"}


def variants(name: str, city: str, sunday: datetime.date, site: str | None, golden: str = "") -> dict[str, dict | None]:
    day = f"{sunday:%B} {sunday.day}, {sunday.year}"
    if "--round2" in sys.argv:  # ideas tested after iteration 1
        short = f"{sunday.month}/{sunday.day}/{sunday:%y}"
        person = " ".join(w for w in golden.split() if w.lower() not in TITLES)
        own = SOCIAL + ([site] if site else [])
        return {
            "H podcast": dict(query=f"{name} podcast {day}", include_domains=["podcasts.apple.com"]),
            "I site short date": dict(query=f"{name} sermon {short}", include_domains=[site]) if site else None,
            "K open podcast": dict(query=f"{name} {city} sermon podcast {day}"),
            "V name + date": dict(query=f"{person} {name} {sunday:%B} {sunday.day}", include_domains=own),
            "W name, youtube": dict(query=f"{person} {name} {day}", include_domains=["youtube.com"]),
        }
    week_before = str(sunday - datetime.timedelta(days=7))
    week_after = str(sunday + datetime.timedelta(days=7))
    own = SOCIAL + ([site] if site else [])
    return {
        "A skill now": dict(query=f"{name} {city} this Sunday pastor speaking", include_domains=SOCIAL,
                            start_date=week_before),
        "B open + date": dict(query=f"{name} {city} sermon {day}"),
        "C youtube + date": dict(query=f"{name} sermon {day}", include_domains=["youtube.com"]),
        "D site + date": dict(query=f"{name} message {day}", include_domains=[site]) if site else None,
        "E own + date": dict(query=f"{name} {city} Sunday {day} pastor message", include_domains=own),
        "F own + window": dict(query=f"{name} {city} Sunday pastor message", include_domains=own,
                               start_date=week_before, end_date=week_after),
        "G own + date x5": dict(query=f"{name} {city} Sunday {day} pastor message", include_domains=own,
                                chunks_per_source=5, max_results=10),
    }


def date_pattern(d: datetime.date) -> re.Pattern:
    month = f"{d:%B}"
    return re.compile(
        rf"\b{month[:3]}[a-z]*\.? {d.day}(?!\d)|\b0?{d.month}[/.-]0?{d.day}(?!\d)|{d:%Y-%m-%d}", re.I
    )


def name_pattern(golden: str) -> re.Pattern:
    parts = [w for w in golden.lower().split() if w not in TITLES]
    return re.compile(rf"\b{re.escape(parts[-1])}\b|{re.escape(''.join(parts))}", re.I)


def search(tavily: TavilyClient, params: dict) -> list[dict]:
    try:
        return tavily.search(**{"search_depth": "advanced", "max_results": 8, "chunks_per_source": 3, **params}).get(
            "results", []
        )
    except Exception as exc:
        return [{"url": "ERROR", "title": str(exc), "content": ""}]


def speaker_probe(tavily: TavilyClient) -> None:
    cases = [json.loads(line) for line in (ROOT / "evals" / "cases.jsonl").read_text().splitlines() if line.strip()]
    items = [c for c in cases if "church" in c and not c.get("made_up") and c["golden"].lower() not in NOT_KNOWN]
    jobs = []
    for c in items:
        name, city = c["church"].rsplit(", ", 1)
        site = next((s for key, s in SITES.items() if key in name.lower()), None)
        sunday = datetime.date.fromisoformat(c["sunday"])
        for label, params in variants(name, city, sunday, site, c["golden"]).items():
            if params:
                jobs.append((c, label, params))

    with ThreadPoolExecutor(max_workers=3) as pool:
        found = list(pool.map(lambda j: search(tavily, j[2]), jobs))

    labels = list(variants("x", "y", datetime.date(2026, 1, 4), "z"))
    table: dict[tuple, str] = {}
    saved = []
    for (c, label, params), results in zip(jobs, found):
        names, dates = name_pattern(c["golden"]), date_pattern(datetime.date.fromisoformat(c["sunday"]))
        mark, best = ".", None
        for r in results:
            text = f"{r.get('title', '')} {r.get('content', '')}"
            if r["url"] == "ERROR":
                mark, best = "E", r["title"]
                break
            if names.search(text):
                dated = bool(dates.search(text))
                if dated or mark == ".":
                    mark, best = ("D" if dated else "n"), r["url"]
                if dated:
                    break
        table[(c["id"], label)] = mark
        saved.append({"case": c["id"], "variant": label, "params": params, "mark": mark, "best": best,
                      "results": results})

    print(f"{len(jobs)} Tavily searches\n")
    print(f"{'case':<29}{'golden':<19}" + "".join(f"{label:<18}" for label in labels))
    for c in items:
        print(f"{c['id']:<29}{c['golden'][:17]:<19}" + "".join(f"{table.get((c['id'], l), '-'):<18}" for l in labels))
    print(f"{'dated hits (D)':<48}" + "".join(
        f"{sum(table.get((c['id'], l)) == 'D' for c in items):<18}" for l in labels))
    print(f"{'any hits (D or n)':<48}" + "".join(
        f"{sum(table.get((c['id'], l)) in ('D', 'n') for c in items):<18}" for l in labels))
    path = ROOT / "evals" / "runs" / f"probe-speaker-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, indent=2, ensure_ascii=False))
    print(f"\nSaved {path.relative_to(ROOT)}")


def discovery_probe(tavily: TavilyClient) -> None:
    wanted = ["free chapel", "mariners", "oceans"]
    queries = [
        "churches in 92657 Newport Coast, CA",
        "churches in Newport Coast, CA",
        "churches in Newport Beach, CA",
        "churches in Irvine, CA",
        "largest churches in Irvine, CA",
        "best churches near Newport Coast and Irvine, CA",
        "non-denominational churches in Irvine, CA",
        "list of churches in Irvine, California",
    ]
    print(f"{'query':<52}" + "".join(f"{w:<14}" for w in wanted))
    for q in queries:
        results = search(tavily, dict(query=q, max_results=20))
        text = " ".join(f"{r.get('title', '')} {r.get('content', '')}" for r in results).lower()
        print(f"{q:<52}" + "".join(f"{'yes' if w in text else '.':<14}" for w in wanted))


if __name__ == "__main__":
    load_dotenv(find_dotenv())
    client = TavilyClient()
    discovery_probe(client) if "--discovery" in sys.argv else speaker_probe(client)
