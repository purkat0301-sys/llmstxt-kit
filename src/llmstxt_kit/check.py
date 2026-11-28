"""Validate an llms.txt file against the llmstxt.org format."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

LINK_ITEM = re.compile(r"^-\s+\[([^\]]+)\]\(([^)\s]+)\)(?::\s*(.*))?$")


@dataclass
class Problem:
    line: int
    level: str  # error | warn
    message: str


def check_text(text: str, root: Path | None = None, base_url: str = "") -> list[Problem]:
    probs: list[Problem] = []
    lines = text.splitlines()
    nonblank = [(i + 1, l) for i, l in enumerate(lines) if l.strip()]
    if not nonblank or not re.match(r"^#\s+\S", nonblank[0][1]):
        probs.append(Problem(nonblank[0][0] if nonblank else 1, "error", "file must start with an H1 title (# Name)"))
    h1s = [n for n, l in nonblank if re.match(r"^#\s", l)]
    if len(h1s) > 1:
        probs.append(Problem(h1s[1], "error", "only one H1 is allowed"))
    if len(nonblank) > 1 and not nonblank[1][1].startswith(">"):
        probs.append(Problem(nonblank[1][0], "warn", "no blockquote summary (> ...) after the title"))
    in_section = False
    seen_urls: dict[str, int] = {}
    for n, l in nonblank:
        if re.match(r"^###+\s", l):
            probs.append(Problem(n, "warn", "use H2 (##) for sections; deeper headings are not part of the format"))
        if l.startswith("## "):
            in_section = True
            continue
        if not in_section:
            continue
        if l.startswith("- ") or l.startswith("* "):
            m = LINK_ITEM.match(l.replace("* ", "- ", 1))
            if not m:
                probs.append(Problem(n, "error", "list item must be '- [name](url)' optionally followed by ': notes'"))
                continue
            url = m.group(2)
            if url in seen_urls:
                probs.append(Problem(n, "warn", f"duplicate link (also on line {seen_urls[url]})"))
            seen_urls.setdefault(url, n)
            if root is not None:
                local = url
                if base_url and url.startswith(base_url.rstrip("/") + "/"):
                    local = url[len(base_url.rstrip("/")) + 1:]
                if not re.match(r"^[a-z]+://", local):
                    target = Path(root) / local.split("#")[0]
                    candidates = [target, target.with_suffix(".mdx"), target.with_suffix(".md"), target / "index.md"]
                    if not any(c.exists() for c in candidates):
                        probs.append(Problem(n, "error", f"link target not found in {root}: {local}"))
    if not any(l.startswith("## ") for _, l in nonblank):
        probs.append(Problem(1, "warn", "no H2 sections with links"))
    return probs
