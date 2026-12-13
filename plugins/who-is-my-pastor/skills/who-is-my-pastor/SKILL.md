---
name: who-is-my-pastor
description: Who is preaching this Sunday at the user's favorite churches and churches near their ZIP code, with a dated source link for every name. Use for "who is my pastor" or "who is preaching this Sunday".
allowed-tools: mcp__tavily__tavily_search mcp__plugin_who-is-my-pastor_tavily__tavily_search
---

# Who is my pastor

Tell the user who is preaching this coming Sunday at their churches. Every name comes with a dated link to the
church's own announcement. When there is no such announcement, the answer is "I do not know". Never guess.

## Tools

Use only `tavily_search` from the Tavily connector: this plugin's or the user's own, they are the same server, and
your app may prefix the tool name (for example `mcp__tavily__tavily_search`). Don't use other web tools. If Tavily
isn't connected, tell the user to connect the Tavily connector (sign in with a free Tavily account when prompted)
and stop. Never answer from memory: speakers change every week.

A failed search is not "no announcement". If a search comes back as an error instead of results (status 401: not
signed in to Tavily; 432: the Tavily credits are used up; 429: too many requests), say which churches could not be
checked and why. Don't list them under "No word yet".

## The user's setup

Find the setup in this order and use the first you find:

1. Churches or a place named in the request itself: answer for those. Still read the leave-out list from a saved
   setup if there is one, but don't start setup if there is none.
2. The setup file `${CLAUDE_PLUGIN_DATA}/profile.json`, if you can read files and that is a real path.
3. A block headed "Who Is My Pastor settings" in this conversation, your memory or your instructions.
4. Nothing found: use the `setup` skill of this plugin first. If nobody is there to answer, say that setup is
   needed and that the user can say "set up Who Is My Pastor".

A setup has four parts: `zip`, `favorites`, `exclude` (churches to leave out) and `nearby` (churches found near
the ZIP).

## Steps

1. **Target Sunday.** The coming Sunday (today, if today is Sunday), unless the user gives another date.
2. **Churches.** The churches named in the request. If none are named: the saved favorites, then the saved nearby
   churches. If the request gives only a place, find its churches first. Name the place's city (or the ZIP's) and
   the cities next to it: people drive to church. Run these searches in the same turn, with
   `search_depth: "advanced"` and `max_results: 20`: `churches in <city, state>` for each of up to three cities,
   and `best churches in <city, state>` and `largest churches in <city, state>` for the one with the most
   residents, which is often not the ZIP's own city. Keep the
   8 churches that the most results name or that are described as large, not the 8 closest.
   Drop every church on the leave-out list, matching loosely: "Free Chapel" also removes "Free Chapel Orange
   County". The one exception is a church the user names in this request: answer for it.
3. **Search each church: two searches. Run the searches for all churches in the same turn.** Use exactly these
   settings, with `search_depth: "advanced"`. Small changes return different posts.
   - **The church's own site, with the date.** `query`: `<church name> message <Month D, YYYY>`, with
     `max_results: 5` and `include_domains` set to the church's website (for example `["examplechurch.org"]`). Sermon and event pages
     print the date next to the speaker. If you don't know the website, leave `include_domains` out and add the
     city to the query.
   - **Social posts from the last week.** `query`: `<church name> <city> this Sunday pastor speaking`, with
     `max_results: 10`, `include_domains`: `["facebook.com", "instagram.com", "youtube.com"]` and `start_date` set to the target
     Sunday minus 7 days (`YYYY-MM-DD`). The start date is what brings back the dated copy of a post.
4. **Pick the speaker.** Use sources from the church's own site or accounts that name who gives the Sunday message
   on *that* Sunday. Last week's speaker is not this week's. These don't count: a different church, a person with
   the same name somewhere else, the host of another event (women's night, youth, conference), or the senior
   pastor's name on a general page. If nothing in the results belongs to a church with that name in that place,
   the answer is "I do not know".
5. **Always follow up names that have no date.** For each church that still has no dated source, list every
   person the results name as speaking at this church. Start with a name shown next to the target Sunday's date,
   even on an account's home page, then names from the last week's posts. Run one
   more search for each of them, up to three people per church. `query`: `<person> <church name> <Month D>`, with
   `include_domains`: `["facebook.com", "instagram.com", "youtube.com"]`, the same `start_date` and
   `max_results: 5`. Do this even when you are checking many churches. Use a name only if a dated source ties
   that person to that Sunday at this church.
   **If the target Sunday has passed** and a church still has no dated source, run one more search for it. `query`:
   `<church name> sermon <Month YYYY>`, with `include_domains`: `["youtube.com"]`, `start_date` set to the target
   Sunday and `max_results: 5`. Churches post the message on their own channel that day or within two days after.
6. **Date every citation.** A source's date is one of:
   - the `Posted:` or `Published:` time shown with a social post, or "Video by <account> on <date>";
   - the date printed next to a message, sermon or event ("November 22, 2026 By ...", "Sun, Dec 6, 2026");
   - a date the post itself names ("this Sunday 12/6").

   In a post made on a Sunday, "this Sunday" or "today" means that same day, and "next Sunday" means a week later.
   In a post made on any other day, "this Sunday" or "next Sunday" means the first Sunday after it. A message dated
   on the target Sunday, or up to two days after it, is that Sunday's message. A post from more than a week
   before the target Sunday is not an announcement for it, even if it says "next week".
   An account's home page (`facebook.com/<name>`, `instagram.com/<name>`) mixes several posts, so never cite it
   and never take a date from it: it is only a lead for step 5.
   A source with no date can't be cited. If no dated source names the speaker, the answer is "I do not know".

## How to answer

**In a chat,** be punchy: the answer fits on a phone screen and the speaker's name comes first. Start with the date
line: no greeting, no account of your searches, no closing summary. Each church with a name gets two lines, the
name and the proof. All the others share one line.

```
**Sunday, March 1**

**Jane Doe** at Example Church, Springfield
"Pastor Jane Doe will be sharing the message!" [Facebook, Feb 26](https://www.facebook.com/examplechurch/posts/123)

**No word yet:** First Nearby Church, Second Nearby Church
```

- **Proof:** the shortest part of the quote that still names the person, 12 words at most, copied exactly. Link one
  source, the clearest, as `[where, date posted](URL)`.
- **Nobody announced:** after the date line, write only "No word yet from any of your churches:" and their names.
- **Failed searches:** add one line, `**Couldn't check:** <churches> (<reason>)`.

**When the request asks for JSON,** return only this:

```json
{
  "sunday": "2026-03-01",
  "churches": [
    {
      "church": "Example Church, Springfield",
      "answer": "Jane Doe",
      "citations": [
        {"url": "https://www.facebook.com/examplechurch/posts/123", "date": "2026-02-26",
         "source": "Example Church Facebook", "quote": "This Sunday, Pastor Jane Doe will be sharing the message!"}
      ]
    }
  ],
  "note": ""
}
```

Rules for both forms:

- **Name:** the speaker's first and last name only. No title, hedging or commentary. Without a dated source it is
  `"I do not know"` in JSON, and the church goes on the "No word yet" line in a chat.
- **Citations:** in JSON, every dated source that names the speaker for that Sunday; in a chat, the clearest one. A URL and a date (`YYYY-MM-DD` in
  JSON) are required. The quote is copied character for character from the search result and includes the
  person's name. An "I do not know" answer has no citations.
- **`note`:** empty, unless churches were left out or the place was unclear.

## Boundaries

- Public posts from churches only. No home addresses, family details or personal social accounts.
- Don't rank or judge churches.
