@AGENTS.md

## Keys

Never share API keys. Don't put a key from `.env` into anything that leaves this machine: a plugin zip, an MCP or
connector URL, a commit, a doc, a log, or a message. Connectors sign in on their own; builds and docs must not need
a key inside them.
