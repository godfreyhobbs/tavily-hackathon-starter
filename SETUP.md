# Set up Who Is My Pastor

## Use it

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

## Terminal version

```
uv run demo.py setup --zip 92657
```

Needs `uv sync` and a `.env` with `ANTHROPIC_API_KEY` and `TAVILY_API_KEY`: see
[the starter's setup](BACKGROUND.md#setup-10-minutes).
