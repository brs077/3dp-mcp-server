#!/usr/bin/env python3
"""Generate docs/README.md and docs/tools/<tool>.md from TOOLS.md.

TOOLS.md is the single source of truth; do not edit the files under docs/ by hand.

    python scripts/build_docs.py          # rewrite docs/
    python scripts/build_docs.py --check  # exit 1 if docs/ is out of date
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "TOOLS.md")
DOCS = os.path.join(ROOT, "docs")
NOTICE = "<!-- Generated from TOOLS.md by scripts/build_docs.py. Do not edit by hand. -->"


def parse(text: str):
    """Return (conventions block, [(category, [(tool, body), ...]), ...])."""
    intro, _, rest = text.partition("\n## Table of Contents")
    conventions = intro.split("\n", 1)[1].strip().removesuffix("---").strip()
    conventions = conventions.split("\n\n", 1)[1].strip()  # drop the "Complete documentation..." line
    conventions = re.sub(r"\A\*\*Conventions[^\n]*\n", "", conventions)  # the index has its own heading

    categories = []
    for chunk in re.split(r"^## ", rest, flags=re.M)[1:]:
        title, _, body = chunk.partition("\n")
        tools = []
        for section in re.split(r"^### ", body, flags=re.M)[1:]:
            heading, _, content = section.partition("\n")
            name = heading.strip().strip("`")
            content = re.sub(r"\n---\s*$", "", content.strip()).strip()
            tools.append((name, content))
        if tools:
            categories.append((title.strip(), tools))
    return conventions, categories


def summary(body: str) -> str:
    """First sentence of a tool's description, for the index table."""
    first = body.split("\n\n", 1)[0].replace("\n", " ").strip()
    match = re.match(r"(.+?[.!?])(\s|$)", first)
    return (match.group(1) if match else first).replace("|", "\\|")


def build(text: str) -> dict:
    """Map each output path (relative to docs/) to its content."""
    conventions, categories = parse(text)
    count = sum(len(tools) for _, tools in categories)
    files = {}

    index = [
        NOTICE, "",
        "# 3DP MCP Server — Tool Reference", "",
        f"Documentation for all {count} MCP tools provided by `3dp-mcp-server`. "
        "Each tool has its own page with parameters, examples, and tips. "
        "The same content is available on one page in [TOOLS.md](../TOOLS.md).", "",
        "## Conventions", "", conventions, "",
    ]
    for category, tools in categories:
        index += [f"## {category}", "", "| Tool | Description |", "|------|-------------|"]
        for name, body in tools:
            index.append(f"| [{name}](tools/{name}.md) | {summary(body)} |")
            files[f"tools/{name}.md"] = "\n".join([
                NOTICE, "",
                f"# `{name}`", "",
                f"**Category:** {category}", "",
                body, "",
                "---", "",
                "[Back to Tool Index](../README.md)", "",
            ])
        index.append("")
    files["README.md"] = "\n".join(index)
    return files


def main() -> int:
    with open(SOURCE, encoding="utf-8") as f:
        files = build(f.read())

    existing = {"README.md"} if os.path.exists(os.path.join(DOCS, "README.md")) else set()
    tools_dir = os.path.join(DOCS, "tools")
    if os.path.isdir(tools_dir):
        existing |= {f"tools/{n}" for n in os.listdir(tools_dir) if n.endswith(".md")}

    stale = sorted(existing - set(files))
    changed = []
    for rel, content in files.items():
        path = os.path.join(DOCS, rel)
        current = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                current = f.read()
        if current != content:
            changed.append(rel)

    if "--check" in sys.argv:
        if changed or stale:
            print("docs/ is out of date; run: python scripts/build_docs.py")
            for rel in changed:
                print(f"  needs update: docs/{rel}")
            for rel in stale:
                print(f"  should be removed: docs/{rel}")
            return 1
        print(f"docs/ is up to date ({len(files)} files)")
        return 0

    os.makedirs(tools_dir, exist_ok=True)
    for rel in changed:
        with open(os.path.join(DOCS, rel), "w", encoding="utf-8") as f:
            f.write(files[rel])
    for rel in stale:
        os.remove(os.path.join(DOCS, rel))
    print(f"wrote {len(changed)} file(s), removed {len(stale)}, {len(files) - len(changed)} unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
