# Who Is My Pastor

Who is preaching this Sunday at your favorite churches and at churches near your ZIP code? You get a name for each
church, with a dated link to the church's own announcement, found with Tavily search. When a church hasn't
announced anyone, it says so instead of guessing.

## Set up (one answer)

After installing, say **"set up Who Is My Pastor"** and answer one question:

- your ZIP code
- favorite churches (optional)
- churches to leave out (optional)

Setup finds churches near you, saves your answers, and ends with a sample run for this Sunday. After that, ask
**"who is my pastor?"** any time. Say "change my Who Is My Pastor setup" to change it, for example to leave a
church out.

## Install in claude.ai and Claude Duet

1. Build the zip from the repo root: `uv run scripts/build_duet_plugin.py --with-key` (puts the Tavily key from
   `.env` into the zip), or without `--with-key` to sign in to Tavily yourself.
2. In claude.ai: Plugins (https://claude.ai/plugins) > Add > Upload plugin, and choose the zip from `dist/`.
3. On the plugin's page, open Connectors and connect Tavily.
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

- **Tavily:** every lookup is a Tavily search. The search text (church names, your city) goes to Tavily
  (https://www.tavily.com/privacy). A run for 6 churches is about 15 to 25 searches.
- **Your setup:** ZIP code and church lists. Claude Code keeps them in a file in the plugin's data folder; claude.ai
  and Duet keep them in Claude's memory. If memory declines to keep church names, turn on "Include sensitive
  topics in memory" in Settings, or run setup again in the same conversation.
- Nothing else is stored, and it only reads public posts from churches.

## Output

```
Sunday, March 1

**Example Church, Springfield: Jane Doe**
"This Sunday, Pastor Jane Doe will be sharing the message!"
Example Church Facebook, posted Feb 26: https://www.facebook.com/examplechurch/posts/123

No speaker announced yet: First Nearby Church, Second Nearby Church.
```
