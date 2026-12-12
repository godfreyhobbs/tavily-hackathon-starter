---
name: who-is-my-pastor
description: |
  Use when someone asks who is preaching this Sunday (or on a given Sunday) at a set of churches, or at all churches in a ZIP, neighborhood or city. Answers with one name per church, each backed by dated, linked posts from the church itself, found with Tavily search.
---

# Who is my pastor

For each church, find who is preaching on the target Sunday, using live Tavily search of the church's own posts.

## Tools

Use only `tavily_search` from the Tavily connector bundled with this plugin (your app may prefix it, e.g.
`mcp__tavily__tavily_search`). Don't use other web tools. If Tavily isn't connected, tell the user to connect it
(sign in at app.tavily.com when prompted) and stop. Never answer from memory: speakers change every week.

## Steps

1. **Target Sunday.** Use the date the user gives; otherwise the coming Sunday (today, if today is Sunday).
2. **Churches.**
   - If the user names churches (or you remember "my churches" from earlier), use those.
   - If they give a location, cover that place and the cities next to it: people drive to church. Make one search
     per city, `churches in <city, state>`, with `search_depth: "advanced"`, `max_results: 20` (for ZIP 92657 that
     is Newport Coast, Newport Beach and Irvine). List the churches the results name, remove duplicates, and keep
     up to 15, largest and best-known first. If there are more, say so in the `note` field.
3. **Search each church.** Make one search per church:
   - `query`: `<church name> <city> this Sunday pastor speaking`
   - `include_domains`: `["facebook.com", "instagram.com", "youtube.com"]` plus the church's own website domain, if
     known.
   - `start_date`: the target Sunday minus 7 days. Set `search_depth` to `"advanced"` and `chunks_per_source` to `3`.
   If that finds nothing usable, run one more search without `start_date`, with `time_range: "week"`.
4. **Pick the speaker.** Use posts from the church's own account or site that name the speaker for *that* Sunday
   ("this Sunday" or "next Sunday", posted in the days before it). Last week's speaker is not this week's. A post
   about a different church, or someone with the same name elsewhere, doesn't count.
5. **Every citation needs a URL and a date.** Use the date the source shows (post date, or the Sunday it announces).
   A source with no date can't be cited. If no dated source names the speaker, the answer is `"I do not know"`. Never guess.

## Output

Return only this JSON:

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

- **answer:** the speaker's name only (first and last). No title, hedging or commentary. `"I do not know"` if no dated
  source names them.
- **citations:** every dated source that names the answer for that Sunday. `url` and `date` (`YYYY-MM-DD`) are
  required. `quote` is the exact text that names the person. An `"I do not know"` answer has no citations.
- **note:** empty, unless churches were left out or the location was unclear.

## Boundaries

- Public posts from churches only. No home addresses, family details or personal social accounts.
- Don't rank or judge churches.
