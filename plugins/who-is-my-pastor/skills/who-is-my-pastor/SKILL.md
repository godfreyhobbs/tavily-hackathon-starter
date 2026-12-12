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
     up to 15. Keep first the churches that several results name or that are described as large; they are the
     ones most people there attend. If there are more, say so in the `note` field.
3. **Search each church: two searches, in the same turn.** Set `search_depth: "advanced"` on both. Don't use
   `start_date` or `time_range`: they hide the posts that matter.
   - **The church's own site, with the date.** `query`: `<church name> message <Month D, YYYY>`, with
     `include_domains` set to the church's website (for example `["examplechurch.org"]`). Sermon and event pages
     print the date next to the speaker. If you don't know the website, leave `include_domains` out and add the
     city to the query.
   - **Social posts.** `query`: `<church name> <city> this Sunday pastor speaking`, with `include_domains`:
     `["facebook.com", "instagram.com", "youtube.com", "tiktok.com"]`. Use this wording for past Sundays too: it finds the
     church's "this Sunday" announcements, which name the speaker.

   When you are checking more than 5 churches, set `max_results: 5` on these searches.
4. **Only what was posted before that Sunday counts.** The job is to know the speaker before the service. Use
   announcements posted before the target Sunday: "this Sunday", "next Sunday", "join us on <date>". Never use
   anything posted on or after that Sunday: sermon recordings, message archives, podcast episodes, or recaps
   ("what a Sunday"). This holds when the Sunday is already in the past: answer as you would have on the Saturday
   before it.

   **Pick the speaker.** Use sources from the church's own site or accounts that name who gives the Sunday message
   on *that* Sunday. Last week's speaker is not this week's. These don't count: a different church, a person with
   the same name somewhere else, the host of another event (women's night, youth, conference), or the senior
   pastor's name on a general page.
   **One campus of a bigger church.** If the church is a satellite campus (its name adds a place to a bigger
   church's name, like "Example Church Orange County"), a message list for the whole church, or a post from the
   main campus, doesn't tell you who spoke at this campus. Count only sources that name this campus or come from
   its own page or account.
5. **Follow up once when a name has no date.** If a source names a likely speaker for that Sunday but shows no
   date, run one more search for that person. `query`: `<person> <church name> <Month D>`, with `include_domains`
   set to the four social sites plus the church's website. Use the name only if this search returns a source
   posted before that Sunday that ties the person to that Sunday at this church.
6. **Date every citation.** The date is when the source was posted: the `Posted:` time shown with a social post, or
   a posting date printed on the page. It must be earlier than the target Sunday.
   A post that says "this Sunday" or "next Sunday" means the first Sunday after its posted date.
   A source with no posting date can't be cited. If no source posted before that Sunday names the speaker, the
   answer is `"I do not know"`. Never guess.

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
- **citations:** every source posted before that Sunday that names the answer for it. `url` and `date`
  (`YYYY-MM-DD`, the posting date) are required. `quote` is copied character for character from the search result and includes the person's name.
  An `"I do not know"` answer has no citations.
- **note:** empty, unless churches were left out or the location was unclear.

## Boundaries

- Public posts from churches only. No home addresses, family details or personal social accounts.
- Don't rank or judge churches.
