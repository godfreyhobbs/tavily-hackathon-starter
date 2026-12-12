"""Test the search step for 92657 with live Tavily only (no Claude).

For each church, run several query variants and keep the snippets that look like a speaker
announcement for the target Sunday. Everything is saved for review.

    uv run evals/tavily_probe.py
"""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from tavily import TavilyClient

SUNDAY = "2026-12-13"
WEEK_START = "2026-12-06"
SOCIAL = ["facebook.com", "instagram.com", "youtube.com"]

# Churches from the 2026-12-12 Claude run for 92657 (location step), with official sites where known.
CHURCHES = [
    ("Free Chapel Orange County", "Irvine", "freechapel.org"),
    ("Mariners Church", "Irvine", "marinerschurch.org"),
    ("Newport Church", "Newport Coast", "newportchurch.com"),
    ("Newport Coast Lighthouse", "Newport Coast", None),
    ("St. Mark Presbyterian Church", "Newport Beach", "stmarkpresbyterian.org"),
    ("St. Andrew's Presbyterian Church", "Newport Beach", "standrewspres.org"),
    ("Our Lady Queen of Angels", "Newport Beach", "olqa.org"),
    ("Harvest Christian Fellowship Orange County", "Irvine", "harvest.org"),
    ("Saddleback Church", "Irvine", "saddleback.com"),
    ("Woodbridge Community Church", "Irvine", None),
    ("Newport Center United Methodist Church", "Corona del Mar", None),
    ("Christ Church by the Sea", "Newport Beach", None),
    ("Liberty Baptist Church", "Newport Beach", None),
    ("St. Matthew's Church", "Newport Beach", "stmatthewsnewport.com"),
    ("Newport Harbor Lutheran Church", "Newport Beach", None),
]


def variants(name: str, city: str, site: str | None) -> dict[str, dict]:
    domains = SOCIAL + ([site] if site else [])
    return {
        "A_skill_now": dict(query=f"{name} {city} this Sunday pastor speaking", include_domains=SOCIAL,
                            start_date=WEEK_START),
        "B_social+site_week": dict(query=f"{name} {city} this Sunday pastor speaking", include_domains=domains,
                                   time_range="week"),
        "C_open_dated_query": dict(query=f"{name} {city} December 13 2026 sermon speaker", start_date=WEEK_START),
        "D_site_only": dict(query=f"{name} December 13 2026 sermon", include_domains=[site]) if site else None,
    }


DATE_HINT = re.compile(r"dec(ember)?\.? ?13|12/13|this sunday|next sunday|this weekend|tomorrow", re.I)
SPEAKER_HINT = re.compile(r"pastor|speaking|sermon|message|preach|rev\.|fr\.|father", re.I)


def run(tavily: TavilyClient, church: tuple, label: str, params: dict) -> dict:
    try:
        r = tavily.search(search_depth="advanced", max_results=8, chunks_per_source=3, **params)
    except Exception as exc:
        return {"church": church[0], "variant": label, "params": params, "error": str(exc), "results": []}
    hits = []
    for x in r.get("results", []):
        text = f"{x.get('title', '')} {x.get('content', '')}"
        if church[0].split()[0].lower() in text.lower() or (church[2] and church[2] in x["url"]):
            if DATE_HINT.search(text) and SPEAKER_HINT.search(text):
                hits.append({"url": x["url"], "date": x.get("published_date"), "snippet": text[:400]})
    return {"church": church[0], "variant": label, "params": params, "n_results": len(r.get("results", [])),
            "hits": hits, "results": r.get("results", [])}


def main() -> None:
    load_dotenv(find_dotenv())
    tavily = TavilyClient()
    jobs = [(c, label, p) for c in CHURCHES for label, p in variants(*c).items() if p]
    with ThreadPoolExecutor(max_workers=6) as pool:
        out = list(pool.map(lambda j: run(tavily, *j), jobs))

    path = Path(__file__).parent / "runs" / f"tavily-probe-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))

    labels = sorted({o["variant"] for o in out})
    print(f"{len(jobs)} Tavily searches · saved {path.name}\n")
    print("church".ljust(44) + "".join(label[:18].ljust(20) for label in labels))
    for c in CHURCHES:
        row = {o["variant"]: o for o in out if o["church"] == c[0]}
        cells = []
        for label in labels:
            o = row.get(label)
            cells.append("-" if not o else ("ERR" if o.get("error") else f"{len(o['hits'])} hits / {o['n_results']}"))
        print(c[0][:42].ljust(44) + "".join(cell.ljust(20) for cell in cells))
    print()
    for c in CHURCHES:
        seen = set()
        for o in out:
            if o["church"] != c[0]:
                continue
            for h in o["hits"]:
                if h["url"] in seen:
                    continue
                seen.add(h["url"])
                print(f"## {c[0]} [{o['variant']}] {h['date'] or 'no date'}\n   {h['url']}\n   {h['snippet'][:300]}\n")


if __name__ == "__main__":
    main()
