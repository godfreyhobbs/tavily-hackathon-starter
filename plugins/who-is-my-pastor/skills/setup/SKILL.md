---
name: setup
description: Set up Who Is My Pastor. Use when the user says set up or get started, or wants to change their ZIP code, favorite churches or churches to leave out.
allowed-tools: mcp__tavily__tavily_search mcp__tavily__tavily_extract mcp__plugin_who-is-my-pastor_tavily__tavily_search mcp__plugin_who-is-my-pastor_tavily__tavily_extract
---

# Set up Who Is My Pastor

Setup takes one answer from the user and ends with a real run.

## Setup saved so far

Before asking anything, look for a saved setup: the file `${CLAUDE_PLUGIN_DATA}/profile.json` if you can read files
and that is a real path, or a block headed "Who Is My Pastor settings" in this conversation, your memory or your
instructions. If you find one, the user is changing a setup: keep every part they don't mention.

## Steps

1. **Ask once.** Take what the request already gives (it may arrive as `ARGUMENTS`). In one short message, ask
   for what is still missing:
   - ZIP code (needed)
   - favorite churches (optional)
   - churches to leave out (optional)

   If only the optional parts are missing, don't ask: go on. Don't ask about anything else.
2. **Find churches near the ZIP.** Skip this step when the ZIP is unchanged, no church was taken off the leave-out
   list, and nearby churches are already saved.
   Name the ZIP's city and the cities next to it: people drive to church. Use only `tavily_search` from the Tavily
   connector (your app may prefix the tool name). If Tavily isn't connected, or a search comes back as an error,
   tell the user what is wrong (not connected, not signed in, or credits used up) and stop. Run these searches in
   the same turn, with
   `search_depth: "advanced"` and `max_results: 20`:
   - `churches in <city, state>` for each of up to three cities;
   - `best churches in <city, state>` and `largest churches in <city, state>` for the one of those cities with the
     most residents, which is often not the ZIP's own city.

   List the churches the results name and remove duplicates. Keep up to 6 as `nearby`, written as
   "Church name, City". Write each church's full name as its own site shows it, not an abbreviation: "First
   Baptist Church of Springfield", not "FBC Springfield". Keep first the churches that several results name or
   that are described as large: they are the ones most people there attend. Leave out favorites (they are already covered) and every church on the
   leave-out list, matching loosely: "Free Chapel" also removes "Free Chapel Orange County".
3. **Save the setup,** and say truthfully where it went.
   - If you can write files, write this JSON to `${CLAUDE_PLUGIN_DATA}/profile.json`:

     ```json
     {"zip": "92657", "favorites": ["Example Church, Springfield"], "exclude": ["Other Church"],
      "nearby": ["First Nearby Church, Springfield", "Second Nearby Church, Shelbyville"]}
     ```
   - If that path is not a real folder but you can save memories, save the same four parts under the heading
     "Who Is My Pastor settings", replacing any older one.
   - If nothing can be saved, show the settings in a code block under that heading and tell the user to paste it
     into their instructions for Claude. Never say it was saved when it was not.
4. **Sample run.** Use the `who-is-my-pastor` skill now, for this setup and the coming Sunday, and show its answer.
5. **Close** with one short line: Ask "who is my pastor?" any time. Say "change my Who Is My Pastor setup" to edit it.

Keep every message short and lively. Don't describe your steps or searches.
