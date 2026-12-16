# Who Is My Pastor

Who is preaching this Sunday at your favorite churches and at churches near your ZIP code? You get one line per
church, found with Tavily search:

- **Confirmed:** a dated post from the church's site or accounts, or the lead pastor's own accounts, names the
  speaker for that Sunday. You get a short quote and the dated link.
- **Pick:** when nothing is posted yet, the best guess from the church's own pattern: the current sermon series,
  who preached the last few Sundays, and who preached the same holiday Sunday in past years. Each pick is labeled
  "strong" (two or more signals agree), "likely" (one does) or "unknown" (none do), with one sentence on why, a link
  to the source and when the church usually names its speaker. A pick is never shown as confirmed.

Before it reports a name, it opens the page and checks that the page itself names that person, that church and
that Sunday.

## Set up (one answer)

After installing, say **"set up Who Is My Pastor"** and answer one question:

- your ZIP code
- favorite churches (optional)
- churches to leave out (optional)

Setup finds churches near you, saves your answers, and ends with a sample run for this Sunday. After that, ask
**"who is my pastor?"** any time. Say "change my Who Is My Pastor setup" to change it, for example to leave a
church out.

## Install in claude.ai and Claude Duet

1. Build the zip from the repo root: `uv run scripts/build_duet_plugin.py`. The zip holds no API keys.
2. In claude.ai: Plugins (https://claude.ai/plugins) > Add > Upload plugin, and choose the zip from `dist/`.
3. On the plugin's page, open Connectors, connect Tavily and sign in to your Tavily account.
4. Skills need "Code execution and file creation" turned on in Settings > Capabilities.
5. Duet uses the same account: open Duet and say "set up Who Is My Pastor".

## Install in Claude Code

```
/plugin marketplace add ./
/plugin install who-is-my-pastor@who-is-my-pastor
/mcp                      (choose tavily, sign in once)
/who-is-my-pastor:setup
```

To try it without installing: `claude --plugin-dir plugins/who-is-my-pastor`.

## What it uses and keeps

- **Tavily:** every lookup is a Tavily search or a Tavily page read (extract). The search text (church names,
  your city) and the pages it opens go to Tavily (https://www.tavily.com/privacy). Churches with nothing posted
  yet take extra searches, to build their pick.
- **Your setup:** ZIP code and church lists. Claude Code keeps them in a file in the plugin's data folder; claude.ai
  and Duet keep them in Claude's memory. If memory declines to keep church names, turn on "Include sensitive
  topics in memory" in Settings, or run setup again in the same conversation.
- Nothing else is stored, and it only reads public posts from churches.

Full details: [privacy policy](PRIVACY.md).

## Output

```
Sunday, March 1
1. Example Church: Jane Doe (confirmed). "Pastor Jane Doe will be sharing the message!" [Facebook, Feb 26](https://www.facebook.com/examplechurch/posts/123)
2. Second Church: John Roe (strong). "Hope" has three parts; Roe did part 1 Feb 15 and a guest part 2 Feb 22, so part 3 returns to him. [YouTube, Feb 15](https://www.youtube.com/watch?v=abc123) Names its speaker each Saturday.
3. Third Church: Ann Lee (likely). Lead pastor, back after guest speakers Feb 15 and Feb 22. [YouTube, Feb 22](https://www.youtube.com/watch?v=def456)
4. Fourth Church: unknown. Homilists rotate.
```

Confirmed churches come first, then picks.
