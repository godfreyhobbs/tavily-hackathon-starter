# Who Is My Pastor (Build Day project)

<img src="plugins/who-is-my-pastor/.claude-plugin/icon.png" alt="Who Is My Pastor icon" width="128">

Ask Claude "who is my pastor?" and get who is preaching this Sunday at your favorite churches and at churches near
your ZIP code, found with Tavily. A confirmed name comes with a dated link to the post that names the speaker. When
nothing is posted yet, you get a labeled pick (strong, likely or unknown) based on the church's own pattern: its
sermon series, who preached the last few Sundays, and who preached the same holiday in past years.

**Claude Duet**
![claude-duet.png](assets/claude-duet.png)

- **Plugin for Claude Duet, claude.ai and Claude Code:** [`plugins/who-is-my-pastor/`](plugins/who-is-my-pastor/README.md)
- **Demo script and setup:** [`DEMO.md`](DEMO.md)
- **Terminal version:** `uv run demo.py setup --zip 92657`
- **Golden set and grader:** [`evals/`](evals/)

## Try it

**Plugin name:** `who-is-my-pastor`

In Claude Duet or claude.ai, with the plugin installed and Tavily connected, set it up once:

```
Set up Who Is My Pastor. ZIP 92657, favorites Oceans Church and Free Chapel, nothing to leave out.
```

Then ask any time:

```
Who is my pastor?
```

In Claude Code, the setup command is `/who-is-my-pastor:setup`.

### Install in claude.ai and Claude Duet

1. Build the zip from the repo root: `uv run scripts/build_duet_plugin.py`. The zip holds no API keys.
2. In claude.ai: Plugins (https://claude.ai/plugins) > Add > Upload plugin, and choose the zip from `dist/`.
3. On the plugin's page, open Connectors, connect Tavily and sign in to your Tavily account.
4. Skills need "Code execution and file creation" turned on in Settings > Capabilities.
5. Duet uses the same account: open Duet and say "set up Who Is My Pastor".

### Install in Claude Code

```
/plugin marketplace add ./
/plugin install who-is-my-pastor@who-is-my-pastor
/mcp                      (choose tavily, sign in once)
/who-is-my-pastor:setup
```

To try it without installing: `claude --plugin-dir plugins/who-is-my-pastor`.

## Tavily APIs used

**Tavily Search and Extract.** The plugin calls them as `tavily_search` and `tavily_extract` through the Tavily MCP
server; `demo.py` and the evals call only `TavilyClient.search()` from the Python SDK. Map, Crawl and Research are not
used.

| Job | Tavily settings |
|---|---|
| Find churches near a ZIP | `search_depth: "advanced"`, `max_results: 20` |
| Check the church's own site for that Sunday | `search_depth: "advanced"`, `max_results: 5`, `include_domains`: the church's site |
| Find last week's social posts | `search_depth: "advanced"`, `max_results: 10`, `include_domains`: Facebook, Instagram, YouTube, and **`start_date`**: that Sunday minus 7 days |
| Check the lead pastor's own accounts | the social search again with `max_results: 5` and the lead pastor's name in the query |
| Confirm a name that has no date | the social search again with `max_results: 5` and the person's name in the query |
| Read each page before citing it | `tavily_extract`, several URLs in one call |
| Find the message after that Sunday has passed | `max_results: 5`, `include_domains`: YouTube, `start_date`: that Sunday |
| Pick: the current sermon series | `search_depth: "advanced"`, `max_results: 10`, `include_domains`: the church's site and YouTube |
| Pick: who preached the last few Sundays | `search_depth: "advanced"`, `max_results: 10`, `include_domains`: the church's site and YouTube, `start_date`: that Sunday minus 28 days |
| Pick: the same holiday in past years | `search_depth: "advanced"`, `max_results: 5`, one search per year |

**`start_date`** matters most: it brings back the dated copy of a post, and no name is confirmed without a dated source.

## License

**Who Is My Pastor is proprietary: all rights reserved.** You may install and use it yourself, but you may not copy,
modify or redistribute it without written permission. See the
[plugin license](plugins/who-is-my-pastor/LICENSE) for the files it covers. The Tavily starter code in this repo keeps
its own [MIT license](LICENSE).

**Thanks to Orange County | Claude Community x Tavily Build Day**

Built on the Tavily hackathon starter below.

---

# Tavily Agent Starter

A minimal starter repo for building AI agents with live web access via [Tavily](https://tavily.com).

Every example runs the same agent two ways: without web access, then with Tavily search and extract tools wired in. The whole point is to give you a clean base you can clone, run in two minutes, and fork into whatever you're building.

## Setup (10 minutes)

You need two keys and [uv](https://docs.astral.sh/uv/).

1. **Claude API key:** create one in the [Anthropic Console](https://console.anthropic.com/) → `ANTHROPIC_API_KEY`. At a Build Day, claim your event credits first with the link your host shares, then create the key in that same Console organization.
2. **Tavily API key:** sign up free at [app.tavily.com](https://app.tavily.com/) → `TAVILY_API_KEY`. At a Build Day, redeem the event code your host gives you for extra credits.
3. **Claude Code + the Tavily plugin** (optional, recommended): inside a Claude Code session run `/plugin install tavily --marketplace tavily-ai/skills`.
4. **Clone and install:**

   ```bash
   git clone https://github.com/lakshyaag-tavily/tavily-hackathon-starter
   cd tavily-hackathon-starter
   uv sync
   cp .env.example .env    # paste both keys
   ```

5. **Smoke test:** you should see a cited answer.

   ```bash
   uv run quickstart/claude.py "What shipped in AI this week?"
   ```

No Claude credits yet? One working key per team is enough: pair with a teammate and tell your host.

`quickstart/claude.py`, the Deep Agents script and the notebook all run on Claude with just those two keys. Prefer [Nebius Token Factory](https://tokenfactory.nebius.com/)? Add `NEBIUS_API_KEY` and use `quickstart/agent.py` (Nebius only) or `--provider nebius`.

## Where to start

| Folder / File | What's inside | Best for |
|---|---|---|
| [`quickstart/`](quickstart/) | Plain Python tool-calling loops using `anthropic` (`claude.py`) or `openai` on Nebius (`agent.py`) + `tavily-python` | Dropping into FastAPI, Slack/Discord bots, or custom scripts without an agent framework |
| [`langchain-deepagents/`](langchain-deepagents/) | Interactive Jupyter notebook (`tavily_agent.ipynb`) and CLI script (`agent.py`) built on [LangChain Deep Agents](https://docs.langchain.com/oss/python/deepagents/overview) | Multi-step planning, sub-agents, and live walkthroughs |
| [`IDEAS.md`](IDEAS.md) | The Build Day challenge, three tracks with problem areas, and 6 API examples | Picking a track and scaffolding fast with your coding agent |

More to try once `.env` is ready:

```bash
# Claude + Tavily: the same question without web, then with Tavily
uv run quickstart/claude.py --compare

# LangChain Deep Agents on Claude (multi-step planning)
uv run langchain-deepagents/agent.py
uv run jupyter lab langchain-deepagents/tavily_agent.ipynb

# Nebius Token Factory + Tavily (needs NEBIUS_API_KEY)
uv run quickstart/agent.py --compare
```

## Using Tavily in your coding agent

This repo ships with [`.agents/skills/`](.agents/skills/), [`.mcp.json`](.mcp.json), [`AGENTS.md`](AGENTS.md), and [`CLAUDE.md`](CLAUDE.md), so coding agents already have Tavily SDK docs and MCP config when you open the project.

If you want Tavily set up globally across your coding agents (Claude Code, Cursor, Codex):

```bash
npx @tavily/cli init

# On a remote/SSH VM without a local browser (use SSH port forwarding or set TAVILY_API_KEY):
npx @tavily/cli init --no-browser
```

**Using Claude Code?** You can also install the official plugin directly inside a session to get the skills, hosted MCP server, and session hook together:

```text
/plugin install tavily --marketplace tavily-ai/skills
```

Or from the Anthropic marketplace: `claude plugin install tavily@claude-plugins-official`.

**Want just the skills (or ready-made workflows)?** Browse [skills.tavily.com](https://skills.tavily.com) or install from the CLI:

```bash
npx skills add tavily-ai/skills -y
npx skills add tavily-ai/official-workflows --skill tavily-competitor-analysis -y
```

## License

[MIT](LICENSE)
