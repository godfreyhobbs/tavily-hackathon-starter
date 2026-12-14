# Who Is My Pastor: a Claude Duet plugin

Ask Claude Duet "who is my pastor?" for a set of churches, or every church in a location. For each church you get
the name of who is preaching this Sunday, with a link and a date for every source.

It is a simple Tavily search per church, packaged as one plugin: one skill + the Tavily connector.

## The answer

```json
{
  "sunday": "2026-12-13",
  "churches": [
    {"church": "Free Chapel OC, Irvine", "answer": "Javon Ruff",
     "citations": [{"url": "https://www.facebook.com/freechapeloc/videos/...", "date": "2026-12-07",
                    "source": "Free Chapel OC Facebook", "quote": "next Sunday… Pastor Javon Ruff speaking live!"}]},
    {"church": "Example Church, Irvine", "answer": "I do not know", "citations": []}
  ]
}
```

Three rules:

1. The answer is a name only, or **"I do not know"**.
2. Every citation has a URL and a date. A source with no date can't be cited.
3. No dated source names this Sunday's speaker → "I do not know". Never guess, and never reuse last week's speaker.

## Step 1: Build the eval set

The eval set comes first. Everything after it is measured against it.

1. **Pick the churches.** 10–15 churches around 92657 (Newport Coast, Irvine, Newport Beach). The builder chooses.
2. **Record the truth each Sunday.** For each church, a human writes down who actually preached, from the sermon
   video or the church's own post. One line per church per Sunday in `evals/cases.jsonl`.
3. **Include "I do not know" cases.** If a church posted nothing before a Sunday, the correct answer for that
   Sunday is "I do not know". These cases catch made-up answers.
4. **Start with what we have:** Free Chapel OC, Dec 6 → Jabin Chavez; Dec 13 → Javon Ruff. Both human-verified.
5. **Goal:** 20+ verified church-Sundays before the demo. Backfill past Sundays from sermon videos to get there
   faster.

Each case:

```json
{"church": "Free Chapel OC, Irvine", "sunday": "2026-12-13", "golden": "Javon Ruff", "verified": "human"}
```

## Step 2: Iterate against the eval set

1. Run the skill on every case.
2. Score it (below).
3. Read the failures, change one thing in the skill, and run again.
4. Keep the change only if the score goes up.

Scores, per run:

| Score | Meaning |
|---|---|
| **Correct** | Name matches the human answer, or "I do not know" where that is the truth |
| **Wrong name** | Gave a name that isn't the truth. The worst result, counts as a hallucination |
| **Missed** | Said "I do not know" when a dated source existed. Safe, but not helpful |
| **Citations valid** | Every citation has a URL and a date, and its quote appears in a Tavily result |

Target for the demo: **0 wrong names**, and ≥ 80% correct.

## Step 3: Tavily search

Search only.

| Search | Settings | How many |
|---|---|---|
| Find churches in a location | `search_depth: advanced`, `max_results: 20` | 1 per location |
| Find this Sunday's speaker | Limited to Facebook, Instagram, YouTube and the church's site; posts from the last 7 days | 1 per church |
| Retry | Same, with `time_range: week` instead of a start date | Only if the first finds nothing |

## Step 4: Plugin in Claude Duet

1. Install the plugin once on claude.ai. Duet uses the skills and connectors on the account. (From launch
   coverage; not tested yet.)
2. Test the same questions in Claude Code, claude.ai and Duet.
3. Backup if the plugin listing isn't live: add the Tavily connector (`https://mcp.tavily.com/mcp`) and upload the
   skill on claude.ai.

## Step 5: Phone demo (3 minutes)

1. **The problem.** Search a church on the phone: the listing shows the wrong person, or nobody.
2. **Ask Duet on the phone:** "Who is my pastor this Sunday, for churches in 92657?"
3. **The answer:** one line per church. A name, or "I do not know".
4. **Tap a citation.** It opens the church's own post, dated this week.
5. **Point at an "I do not know".** "It didn't find a dated post, so it didn't guess."
6. **One slide:** the eval table. N verified church-Sundays, correct, wrong names (0), missed.

## Status

| Item | State |
|---|---|
| Plugin (skill + Tavily connector) | Built, passes `claude plugin validate` |
| Skill for many churches, search only | Runs through `demo.py` |
| Eval runner (`evals/run_eval.py`) | Runs the golden set and grades it: precision, recall, F1 |
| Eval set (`evals/cases.jsonl`) | 25 cases, including 3 made-up-church traps and 2 for the leave-out list |
| Tested in Duet | No |

## Risks

| Risk | What we do |
|---|---|
| Tavily often returns social posts with no date | Use the date in the post text or URL. Otherwise "I do not know". Measure this first |
| Too many "I do not know" answers | Track "missed"; improve the search, never the guessing |
| Church list for a location is incomplete | Say so, and let the user name churches |
| Same name, different person | The source must name the church |

## Later

X account, weekly reminders, service times and contacts.
