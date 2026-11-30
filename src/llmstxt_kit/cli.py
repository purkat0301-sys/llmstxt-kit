from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .build import build_llms_full, group_pages, build_llms_txt, stats, total_tokens
from .check import check_text
from .config import ConfigError, load_config
from .docs import load_pages


def _common(sp):
    sp.add_argument("docs", type=Path, help="docs folder (Markdown / MDX)")
    sp.add_argument("--include", action="append", default=[], help="only these globs, e.g. 'guide/**'")
    sp.add_argument("--exclude", action="append", default=[], help="skip these globs, e.g. 'blog/**'")
    sp.add_argument("--drafts", action="store_true", default=None, help="include pages with draft: true")
    sp.add_argument("--config", type=Path, help="settings file (default: llmstxt.toml in the docs folder, then the current folder)")
    sp.add_argument("--no-config", action="store_true", help="ignore llmstxt.toml")


def default_summary(pages) -> tuple[str, str]:
    """Description of the root index page (index / README / _index), else ("", "")."""
    for stem in ("index", "README", "readme", "_index"):
        for pg in pages:
            if len(pg.path.parts) == 1 and pg.path.stem == stem and pg.description:
                return pg.description.strip(), str(pg.path)
    return "", ""


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="llmstxt-kit", description="Build and validate llms.txt from local docs.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="write llms.txt and llms-full.txt")
    _common(b)
    b.add_argument("--name", help="project name for the H1 (default: docs folder name)")
    b.add_argument("--summary", default=None,
                   help="one-line summary for the blockquote (default: the description of index.md / README.md)")
    b.add_argument("--base-url", default=None, help="prefix links, e.g. https://docs.example.com")
    b.add_argument("--url-style", choices=["md", "html", "clean"], default=None, help="link style (default md)")
    b.add_argument("--optional", action="append", default=[], help="globs listed under '## Optional'")
    b.add_argument("--out", type=Path, default=Path("."), help="output folder (default: current folder)")
    b.add_argument("--no-full", action="store_true", help="skip llms-full.txt")
    b.add_argument("--max-tokens", type=int, default=None, help="fail if llms-full.txt is above this estimate")

    s = sub.add_parser("stats", help="token estimate per page, largest first")
    _common(s)
    s.add_argument("--top", type=int, default=15)

    c = sub.add_parser("check", help="validate an llms.txt file")
    c.add_argument("file", type=Path)
    c.add_argument("--root", type=Path, help="docs folder to verify relative links against")
    c.add_argument("--base-url", default="")

    a = p.parse_args(argv)

    if a.cmd == "check":
        probs = check_text(a.file.read_text(encoding="utf-8"), a.root, a.base_url)
        for pr in probs:
            print(f"{a.file}:{pr.line}: {pr.level}: {pr.message}")
        errs = sum(pr.level == "error" for pr in probs)
        print(f"{'✓ valid' if not errs else '✗ invalid'}: {errs} error(s), {len(probs) - errs} warning(s)")
        return 1 if errs else 0

    try:
        cfg = load_config(a.docs, a.config) if not a.no_config else None
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if cfg and cfg.path:
        print(f"  settings from {cfg.path} (command-line options win)")
    # command-line values override the file; glob lists are added together
    include = (cfg.include if cfg else []) + a.include
    exclude = (cfg.exclude if cfg else []) + a.exclude
    drafts = a.drafts if a.drafts is not None else bool(cfg and cfg.drafts)
    pages = load_pages(a.docs, include, exclude, drafts)
    if not pages:
        print(f"no Markdown/MDX pages found in {a.docs}", file=sys.stderr)
        return 1

    if a.cmd == "stats":
        rows = stats(pages)
        total = sum(t for _, t in rows)
        print(f"{'page':<50} {'~tokens':>8}")
        for path, t in rows[:a.top]:
            print(f"{path:<50} {t:>8}")
        print(f"{len(pages)} pages, ~{total} tokens in total")
        return 0

    name = a.name or (cfg.name if cfg else "") or a.docs.resolve().name
    if a.summary is None:
        a.summary = cfg.summary if cfg else ""
    details = cfg.details if cfg else ""
    base_url = a.base_url if a.base_url is not None else (cfg.base_url if cfg else "")
    style = a.url_style or (cfg.url_style if cfg else "") or "md"
    optional = (cfg.optional if cfg else []) + a.optional
    max_tokens = a.max_tokens if a.max_tokens is not None else (cfg.max_tokens if cfg else 0)
    custom = [(s_.title, s_.pages) for s_ in cfg.sections] if cfg else []
    if custom:
        used = {t for t, _ in group_pages(pages, optional, custom)}
        for title, _ in custom:
            if title not in used:
                print(f"  warning: section '{title}' in the config matched no page", file=sys.stderr)
    if not a.summary:
        a.summary, source = default_summary(pages)
        if a.summary:
            print(f"  summary from {source} (use --summary to override)")
        else:
            print("  no --summary and no index page description: llms.txt will have no summary line", file=sys.stderr)
    a.out.mkdir(parents=True, exist_ok=True)
    txt = build_llms_txt(pages, name, a.summary, details, base_url, style, optional, custom)
    (a.out / "llms.txt").write_text(txt, encoding="utf-8")
    sections = len([l for l in txt.splitlines() if l.startswith("## ")])
    print(f"✓ llms.txt       {len(pages)} pages in {sections} sections, ~{total_tokens(txt)} tokens")
    rc = 0
    if not a.no_full:
        full = build_llms_full(pages, name, a.summary, base_url, style, optional, custom)
        (a.out / "llms-full.txt").write_text(full, encoding="utf-8")
        ft = total_tokens(full)
        print(f"✓ llms-full.txt  ~{ft} tokens")
        if max_tokens and ft > max_tokens:
            print(f"✗ llms-full.txt is above --max-tokens {max_tokens}; use --exclude or --optional", file=sys.stderr)
            rc = 1
    largest = stats(pages)[:3]
    print("  largest pages: " + ", ".join(f"{p_} (~{t})" for p_, t in largest))
    return rc


if __name__ == "__main__":
    sys.exit(main())
