"""Read a docs folder into Page objects."""
from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

SUFFIXES = {".md", ".mdx", ".markdown"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "_build", "site", ".next", ".docusaurus"}
ORDER_KEYS = ("sidebar_position", "nav_order", "weight", "order", "position")


@dataclass
class Page:
    path: PurePosixPath  # relative to docs root, posix
    title: str
    description: str
    body: str
    order: float
    section: str
    draft: bool = False

    @property
    def tokens(self) -> int:
        return estimate_tokens(self.body)


def estimate_tokens(text: str) -> int:
    """Fast estimate: ~4 characters per token for Latin text, 1 per CJK character."""
    cjk = len(re.findall(r"[\u3000-\u9fff\uac00-\ud7af]", text))
    return cjk + (len(text) - cjk + 3) // 4


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Minimal YAML-ish frontmatter: `key: value` lines only (no dependency)."""
    text = text.lstrip("\ufeff")
    if not text.startswith("---"):
        return {}, text
    end = re.search(r"^---\s*$", text[3:], re.M)
    if not end:
        return {}, text
    block = text[3:3 + end.start()]
    rest = text[3 + end.end():].lstrip("\n")
    meta = {}
    for line in block.splitlines():
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*$", line)
        if m:
            v = m.group(2)
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            meta[m.group(1)] = v
    return meta, rest


MDX_IMPORT = re.compile(r"^(import|export)\s.+$", re.M)
JSX_SELF = re.compile(r"<[A-Z][\w.]*(\s[^<>]*)?/>")
JSX_PAIR = re.compile(r"</?[A-Z][\w.]*(\s[^<>]*)?>")
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
MDX_COMMENT = re.compile(r"\{/\*.*?\*/\}", re.S)


def clean_body(text: str, mdx: bool) -> str:
    text = HTML_COMMENT.sub("", text)
    if mdx:
        # Keep code fences intact while stripping MDX syntax outside them.
        parts = re.split(r"(^```.*?^```\s*$)", text, flags=re.M | re.S)
        for i in range(0, len(parts), 2):
            p = MDX_IMPORT.sub("", parts[i])
            p = MDX_COMMENT.sub("", p)
            p = JSX_SELF.sub("", p)
            p = JSX_PAIR.sub("", p)
            parts[i] = p
        text = "".join(parts)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def first_heading(body: str) -> str | None:
    m = re.search(r"^#\s+(.+?)\s*#*\s*$", body, re.M)
    return m.group(1).strip() if m else None


def first_paragraph(body: str) -> str:
    in_code = False
    buf: list[str] = []
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not s:
            if buf:
                break
            continue
        if s.startswith(("#", "|", "-", "*", ">", "<", "!", "[!", ":::")) or re.match(r"^\d+\.", s):
            if buf:
                break
            continue
        buf.append(s)
    text = " ".join(buf)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_`]", "", text)
    if len(text) > 200:
        text = text[:197].rsplit(" ", 1)[0] + "..."
    return text


def _matches(rel: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, p.rstrip("/") + "/*") for p in patterns)


def humanize(name: str) -> str:
    name = re.sub(r"^\d+[-_.]", "", name)
    words = name.replace("-", " ").replace("_", " ").split()
    if not words:
        return "Docs"
    acr = {"api", "cli", "sdk", "faq", "ui", "ux", "http", "mcp", "llm", "ai", "json", "sql"}
    out = [w.upper() if w.lower() in acr else w for w in words]
    out[0] = out[0] if out[0].isupper() else out[0].capitalize()
    return " ".join(out)


def load_pages(root: Path, include: list[str] | None = None, exclude: list[str] | None = None,
               include_drafts: bool = False) -> list[Page]:
    root = Path(root)
    pages = []
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() not in SUFFIXES or not p.is_file():
            continue
        rel = PurePosixPath(p.relative_to(root).as_posix())
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if include and not _matches(str(rel), include):
            continue
        if exclude and _matches(str(rel), exclude):
            continue
        meta, body = parse_frontmatter(p.read_text(encoding="utf-8", errors="replace"))
        draft = meta.get("draft", "").lower() == "true" or meta.get("unlisted", "").lower() == "true"
        if draft and not include_drafts:
            continue
        body = clean_body(body, p.suffix.lower() == ".mdx")
        title = meta.get("title") or first_heading(body) or humanize(p.stem)
        desc = meta.get("description") or first_paragraph(body)
        order = 1e9
        for k in ORDER_KEYS:
            try:
                order = float(meta[k])
                break
            except (KeyError, ValueError):
                pass
        if p.stem.lower() in ("index", "readme", "_index") and order == 1e9:
            order = -1
        section = humanize(rel.parts[0]) if len(rel.parts) > 1 else ""
        pages.append(Page(rel, title, desc, body, order, section, draft))
    pages.sort(key=lambda pg: (pg.section != "", pg.section.lower(), pg.order, str(pg.path)))
    return pages
