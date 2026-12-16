@AGENTS.md

## Keys

Never share API keys. Don't put a key from `.env` into anything that leaves this machine: a plugin zip, an MCP or
connector URL, a commit, a doc, a log, or a message. Connectors sign in on their own; builds and docs must not need
a key inside them.

## Pull requests

Always create a pull request. Make every change on a new branch and open a PR into the default branch; never push
straight to the default branch, even for a small fix.

## Who Is My Pastor plugin (plugins/who-is-my-pastor)

The plugin is live in the Claude plugin directory, which refuses updates whose changed files contain code blocks or
web addresses. In every file under plugins/who-is-my-pastor:

- Never use code fences (three backticks). In skills, put examples inside XML tags such as <example> ... </example>
  or <example format="json"> ... </example>. In the README, use plain text.
- No web addresses, domains or markdown links in skills. Only the README's Tavily privacy link and the link fields in
  .claude-plugin/plugin.json may have them.
- No install or download steps, shell or package manager commands, $VARIABLES or ${...} options, settings or
  credentials file names, hook names, agent file names, or character codes like &#39;.
- Before each PR, grep the plugin folder for these and fix every hit.
