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


def group_pages(pages: list[Page], optional: list[str] | None = None,
                custom: list[tuple[str, list[str]]] | None = None) -> list[tuple[str, list[Page]]]:
    """Sections in output order. `custom` = [(title, globs)]: a page goes to the first
    custom section whose globs match it, in the order the globs are listed; other pages
    keep their folder section after the custom ones; `optional` globs win over both."""
    optional = optional or []
    custom = custom or []
    placed: dict[str, list[Page]] = {t: [] for t, _ in custom}
    sections: dict[str, list[Page]] = {}
    opt: list[Page] = []
    ranked: dict[str, list[tuple[int, int, Page]]] = {t: [] for t, _ in custom}
    for n, pg in enumerate(pages):
        if _is_optional(pg, optional):
            opt.append(pg)
            continue
        rel = str(pg.path)
        for title, globs in custom:
            hit = next((i for i, g in enumerate(globs) if _glob_match(rel, g)), None)
            if hit is not None:
                ranked[title].append((hit, n, pg))
                break
        else:
            sections.setdefault(pg.section or "Docs", []).append(pg)
    for title, _ in custom:
        placed[title] = [pg for _, _, pg in sorted(ranked[title], key=lambda x: (x[0], x[1]))]
    for t, items in sections.items():
        if t in placed:  # folder section with the same title as a custom one: append to it
            placed[t].extend(items)
        else:
            placed[t] = items
    out = [(t, items) for t, items in placed.items() if items]
    if opt:
        out.append(("Optional", opt))
    return out


def _glob_match(rel: str, pattern: str) -> bool:
    pattern = pattern.strip()
    if pattern.startswith("./"):
        pattern = pattern[2:]
    return fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(rel, pattern.rstrip("/") + "/*")


def build_llms_txt(pages: list[Page], name: str, summary: str = "", details: str = "",
                   base_url: str = "", style: str = "md", optional: list[str] | None = None,
                   sections: list[tuple[str, list[str]]] | None = None) -> str:
    lines = [f"# {name}", ""]
    if summary:
        lines += [f"> {summary.strip()}", ""]
    if details:
        lines += [details.strip(), ""]
    for title, items in group_pages(pages, optional, sections):
        lines += [f"## {title}", ""]
        for pg in items:
            entry = f"- [{pg.title}]({page_url(pg.path, base_url, style)})"
            if pg.description:
                entry += f": {pg.description}"
            lines.append(entry)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_llms_full(pages: list[Page], name: str, summary: str = "", base_url: str = "", style: str = "md",
                    optional: list[str] | None = None, sections: list[tuple[str, list[str]]] | None = None) -> str:
    """All pages in llms.txt order (custom sections first when given)."""
    out = [f"# {name}", ""]
    if summary:
        out += [f"> {summary.strip()}", ""]
    ordered = [pg for _, items in group_pages(pages, optional, sections) for pg in items] if sections else pages
    for pg in ordered:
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
