@AGENTS.md

## Keys

Never share API keys. Don't put a key from `.env` into anything that leaves this machine: a plugin zip, an MCP or
connector URL, a commit, a doc, a log, or a message. Connectors sign in on their own; builds and docs must not need
a key inside them.

## Pull requests

Always create a pull request. Make every change on a new branch and open a PR into the default branch; never push
straight to the default branch, even for a small fix.
