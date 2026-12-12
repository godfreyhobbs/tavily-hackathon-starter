# Who Is My Pastor

Ask "Who is my pastor this Sunday?" for a set of churches, or for every church in a ZIP or city. You get one name
per church, each backed by dated links to the church's own posts, found through the bundled Tavily connector.

## Install (Claude Code)

```
/plugin marketplace add <github-user>/<repo>
/plugin install who-is-my-pastor@who-is-my-pastor
```

On first use, sign in to Tavily when prompted (free account at https://app.tavily.com).

## Output

```json
{"sunday": "2026-03-01", "churches": [{"church": "Example Church, Springfield", "answer": "Jane Doe",
  "citations": [{"url": "https://...", "date": "2026-02-26", "source": "Example Church Facebook", "quote": "..."}]}]}
```

Every citation has a URL and a date. If no dated source names the speaker, the answer is `I do not know`.

Privacy: searches go to Tavily (https://www.tavily.com/privacy). The plugin stores nothing.
