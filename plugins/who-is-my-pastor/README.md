# Who Is My Pastor

Who is preaching this Sunday at your favorite churches and at churches near your ZIP code? You get one line per
church, found with Tavily search, or with Claude's own web search when Tavily isn't available:

- **Confirmed:** a dated post from the church's site or accounts, or the lead pastor's own accounts, names the
  speaker for that Sunday. You get a short quote and the dated link.
- **Pick:** when nothing is posted yet, the best guess from the church's own pattern: the current sermon series,
  who preached the last few Sundays, and who preached the same holiday Sunday in past years. Each pick is labeled
  "strong" (two or more signals agree), "likely" (one does) or "unknown" (none do), with one sentence on why, a link
  to the source and when the church usually names its speaker. A pick is never shown as confirmed.

Before it reports a name, it opens the page and checks that the page itself names that person, that church and
that Sunday.

## Set up (one answer)

To start, say **"set up Who Is My Pastor"** and answer one question:

- your ZIP code
- favorite churches (optional)
- churches to leave out (optional)

Setup finds churches near you, saves your answers, and ends with a sample run for this Sunday. After that, ask
**"who is my pastor?"** any time. Say "change my Who Is My Pastor setup" to change it, for example to leave a
church out.

## What it uses and keeps

- **Tavily:** the search text (church names, your city) and the pages it opens go to Tavily
  ([Tavily's privacy policy](https://www.tavily.com/privacy)).
- **No Tavily?** If the Tavily connector isn't installed or connected, is out of credits or is busy, it switches to Claude's own web
  search and says so in the answer. You can also ask it to skip Tavily. The same search text and pages then go
  through Claude's web search, under Anthropic's privacy policy.
- **Your setup:** ZIP code and church lists, kept in Claude's memory. If memory declines to keep church names,
  turn on memory for sensitive topics in Claude, or run setup again in the same conversation.
- Nothing else is stored, and it only reads public posts from churches.

Full details: the privacy policy linked on this plugin's listing.

## Output

Sunday, March 1
1. **Jane Doe** at Example Church (confirmed). Sam Lee had last week, and the week before was someone else again. This church rotates like a DJ, and Sunday is Jane's set. Facebook, Feb 26.
2. **John Roe** at Second Church (strong pick). He preached part 1 of "Hope", a guest took part 2, and part 3 is still up for grabs. We're hoping too. YouTube, Feb 15. Names its speaker each Saturday.
3. **Ann Lee** at Third Church (likely pick). Two guest preachers in two weeks, so the lead pastor is due back. The guest parking spot finally gets a Sunday off. YouTube, Feb 22.
4. **Fourth Church:** unknown. Homilists rotate and nobody posts the list. You'll find out when everyone else does: sitting down.

Tag a friend who needs this.

Confirmed churches come first, then picks. Ask for a meetup line to get an invite to connect with other believers
after the service, for churches with a confirmed speaker.
