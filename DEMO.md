# Demo: Who Is My Pastor

One line: ask "who is my pastor?" and get who is preaching this Sunday at churches near you, each name with a
dated link to the church's own announcement. Claude does the reasoning, Tavily does every search.

## Before the demo

1. **Tavily credits.** Put a Tavily key with credits in `.env` as `TAVILY_API_KEY=...`. One setup plus sample run
   is about 20 searches (40 credits). Check what is left:
   `curl -s https://api.tavily.com/usage -H "Authorization: Bearer $TAVILY_API_KEY"`
2. **Build the Duet plugin:** `uv run scripts/build_duet_plugin.py --with-key` → `dist/who-is-my-pastor-with-key.zip`.
   Rebuild whenever the key changes. Don't share the zip: the key is inside.
3. **Install it:** claude.ai > Plugins (https://claude.ai/plugins) > Add > Upload plugin. On the plugin's page open Connectors and
   connect Tavily. In Settings > Capabilities, turn on "Code execution and file creation". On the Tavily
   connector, set `tavily_search` to "Always allow" so the run isn't interrupted.
4. **Rehearse once** a few minutes before going on: run the whole script below. Repeated searches come back
   faster, and you see today's real answer.

## Script (about 2 minutes)

| Step | Say or type | What the audience sees |
|---|---|---|
| 1 | "Set up Who Is My Pastor." | One question: ZIP code, favorite churches, churches to leave out |
| 2 | "92657, no favorites, nothing to leave out." | Churches found near 92657, then the sample run |
| 3 | (sample run) | **Javon Ruff** at Free Chapel Orange County, with a link to the church's Facebook post. Other churches: "No word yet" |
| 4 | Open the source link | The church's own post: "next Sunday... Pastor Javon Ruff speaking live!" |
| 5 | "I don't like Free Chapel. Leave it out." | The setup is updated and the list comes back without Free Chapel |
| 6 | "Who is my pastor?" | The saved setup is used: no questions asked |

Points to make:

- It only names someone when the church itself announced it, with a date. Otherwise it says it doesn't know.
- A made-up church ("Sunday Church") gets "I do not know", not an invented pastor.
- Every search is Tavily: the church's site, and its Facebook, Instagram and YouTube posts from the last week.

## Fallback: the same thing in a terminal

```
uv run demo.py setup --zip 92657                 # finds churches, saves the setup, sample run (about 45 seconds)
uv run demo.py setup --exclude "Free Chapel"     # leave a church out and run again (about 25 seconds)
uv run demo.py                                   # this Sunday, for the saved setup
uv run demo.py "Free Chapel OC, Irvine"          # one church, no setup
```

Each run costs about $0.50 of Claude API credits and about 40 Tavily credits.

## What was tested, and what was not

- Tested live on 2026-12-12 through `demo.py`: setup for 92657 returned Free Chapel Orange County → Javon Ruff with
  the dated source; excluding "Free Chapel" removed it; the Free Chapel lookup returned Javon Ruff 6 of 6 times.
- Not tested: the plugin inside claude.ai or Duet. Rehearse there before presenting.
- The Javon Ruff answer rests on one Facebook post. If Tavily stops returning its dated copy, the honest answer
  becomes "No word yet" ("No speaker announced yet" in the terminal).
