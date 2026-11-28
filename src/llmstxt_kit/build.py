"""Render llms.txt and llms-full.txt."""
from __future__ import annotations

import fnmatch
import re
from pathlib import PurePosixPath

from .docs import Page, estimate_tokens


def page_url(path: PurePosixPath, base_url: str = "", style: str = "md") -> str:
    """style: md (keep .md, best for LLMs), html (.html), clean (no extension, index -> folder)."""
    p = str(path)
    if style in ("html", "clean"):
        p = re.sub(r"\.(md|mdx|markdown)$", ".html" if style == "html" else "", p)
        if style == "clean":
            p = re.sub(r"(^|/)(index|README|_index)$", r"\1", p)
    elif p.endswith(".mdx"):
        p = p[:-4] + ".md"
    if base_url:
        return base_url.rstrip("/") + "/" + p.lstrip("/")
    return p


def _is_optional(page: Page, patterns: list[str]) -> bool:
    rel = str(page.path)
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, p.rstrip("/") + "/*") for p in patterns)


def build_llms_txt(pages: list[Page], name: str, summary: str = "", details: str = "",
                   base_url: str = "", style: str = "md", optional: list[str] | None = None) -> str:
    optional = optional or []
    lines = [f"# {name}", ""]
    if summary:
        lines += [f"> {summary.strip()}", ""]
    if details:
        lines += [details.strip(), ""]
    sections: dict[str, list[Page]] = {}
    opt: list[Page] = []
    for pg in pages:
        if _is_optional(pg, optional):
            opt.append(pg)
        else:
            sections.setdefault(pg.section or "Docs", []).append(pg)
    for title, items in list(sections.items()) + ([("Optional", opt)] if opt else []):
        lines += [f"## {title}", ""]
        for pg in items:
            entry = f"- [{pg.title}]({page_url(pg.path, base_url, style)})"
            if pg.description:
                entry += f": {pg.description}"
            lines.append(entry)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_llms_full(pages: list[Page], name: str, summary: str = "", base_url: str = "", style: str = "md") -> str:
    out = [f"# {name}", ""]
    if summary:
        out += [f"> {summary.strip()}", ""]
    for pg in pages:
        body = pg.body
        # demote headings one level so the file keeps a single H1
        body = re.sub(r"^(#{1,5})(\s)", r"#\1\2", body, flags=re.M)
        if not re.match(r"^##\s", body.lstrip()):
            body = f"## {pg.title}\n\n{body}"
        out += [f"<!-- source: {page_url(pg.path, base_url, style)} -->", body.strip(), ""]
    return "\n".join(out).rstrip() + "\n"


def stats(pages: list[Page]) -> list[tuple[str, int]]:
    return sorted(((str(p.path), p.tokens) for p in pages), key=lambda x: -x[1])


def total_tokens(text: str) -> int:
    return estimate_tokens(text)
