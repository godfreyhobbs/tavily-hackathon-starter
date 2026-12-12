"""Build the plugin zip for claude.ai and Claude Duet.

    uv run scripts/build_duet_plugin.py --with-key   # puts TAVILY_API_KEY from .env into the zip: no Tavily sign-in
    uv run scripts/build_duet_plugin.py              # no key in the zip: you sign in to Tavily when you connect it

Upload the zip at claude.ai: Customize > Plugins > Add > Upload plugin. Duet uses the same account.

A zip built --with-key contains your Tavily key. Don't share it. The dist/ folder is not in git.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "who-is-my-pastor"
DIST = ROOT / "dist"

# Claude Code reads and writes a setup file; chat apps keep the setup in memory. (old text, new text) per skill.
CHAT_EDITS = {
    "setup": [
        (
            "look for a saved setup: the file `${CLAUDE_PLUGIN_DATA}/profile.json` if you can read files\n"
            "and that is a real path, or a block headed",
            "look for a saved setup: a block headed",
        ),
        (
            "   - If you can write files, write this JSON to `${CLAUDE_PLUGIN_DATA}/profile.json`:\n",
            "   The setup has these four parts:\n",
        ),
        (
            "   - If that path is not a real folder but you can save memories, save the same four parts",
            "   - If you can save memories, save these four parts",
        ),
    ],
    "who-is-my-pastor": [
        (
            "2. The setup file `${CLAUDE_PLUGIN_DATA}/profile.json`, if you can read files and that is a real path.\n"
            '3. A block headed "Who Is My Pastor settings" in this conversation, your memory or your instructions.\n'
            "4. Nothing found:",
            '2. A block headed "Who Is My Pastor settings" in this conversation, your memory or your instructions.\n'
            "3. Nothing found:",
        ),
    ],
}


def chat_skill(name: str, text: str) -> str:
    """The skill as chat apps need it: only name and description up top, and no Claude Code-only lines."""
    _, front, body = text.split("---", 2)
    kept = [line for line in front.strip().splitlines() if line.startswith(("name:", "description:"))]
    if len(kept) != 2:
        sys.exit(f"{name}: name and description must each be on one line")
    for old, new in CHAT_EDITS[name]:
        if body.count(old) != 1:
            sys.exit(f"{name}: expected this text once, so the skill has changed: {old.strip()[:70]}")
        body = body.replace(old, new)
    return "---\n" + "\n".join(kept) + "\n---" + body


def check(name: str, text: str) -> None:
    """The upload rules of claude.ai that `claude plugin validate` does not check."""
    front = text.split("---", 2)[1]
    keys = re.findall(r"^([A-Za-z_-]+):", front, re.M)
    description = re.search(r"^description: (.*)$", front, re.M).group(1)
    problems = []
    if keys != ["name", "description"]:
        problems.append(f"frontmatter keys are {keys}")
    if len(description) > 200 or re.search(r"[<>]", description):
        problems.append(f"description is {len(description)} characters or has angle brackets")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        problems.append("name must be lowercase letters, digits and single hyphens")
    for leftover in ("${CLAUDE", "!`", "$ARGUMENTS"):
        if leftover in text:
            problems.append(f"Claude Code-only text left in: {leftover}")
    if problems:
        sys.exit(f"{name}: " + "; ".join(problems))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--with-key", action="store_true", help="Put TAVILY_API_KEY from .env into the connector URL.")
    args = parser.parse_args()

    files: dict[str, str | bytes] = {}
    for path in sorted(PLUGIN.rglob("*")):
        if path.is_file() and path.name != ".DS_Store":
            files[path.relative_to(PLUGIN).as_posix()] = path.read_bytes()

    for name in CHAT_EDITS:
        key = f"skills/{name}/SKILL.md"
        files[key] = chat_skill(name, files[key].decode())
        check(name, files[key])

    servers = json.loads(files[".mcp.json"])
    if args.with_key:
        tavily_key = (dotenv_values(ROOT / ".env").get("TAVILY_API_KEY") or "").strip()
        if not tavily_key:
            sys.exit("TAVILY_API_KEY is empty in .env. Add your key there first.")
        servers["mcpServers"]["tavily"]["url"] = f"https://mcp.tavily.com/mcp/?tavilyApiKey={tavily_key}"
    files[".mcp.json"] = json.dumps(servers, indent=2) + "\n"

    DIST.mkdir(exist_ok=True)
    out = DIST / ("who-is-my-pastor-with-key.zip" if args.with_key else "who-is-my-pastor.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(f"who-is-my-pastor/{name}", data)

    with zipfile.ZipFile(out) as archive:
        names = archive.namelist()
    if names.count("who-is-my-pastor/.claude-plugin/plugin.json") != 1:
        sys.exit("The zip must hold exactly one .claude-plugin/plugin.json")
    print(f"Built {out.relative_to(ROOT)} ({out.stat().st_size:,} bytes, {len(names)} files)")
    for name in names:
        print(f"  {name}")
    print(
        "Tavily: the key from .env is inside this zip. Don't share the file."
        if args.with_key
        else "Tavily: no key inside. Connect Tavily on the plugin's page and sign in."
    )


if __name__ == "__main__":
    main()
