from pathlib import Path, PurePosixPath

from llmstxt_kit.build import build_llms_full, build_llms_txt, page_url
from llmstxt_kit.check import check_text
from llmstxt_kit.cli import main
from llmstxt_kit.docs import clean_body, estimate_tokens, first_paragraph, humanize, load_pages, parse_frontmatter

DOCS = Path(__file__).resolve().parents[1] / "examples" / "docs"


def test_frontmatter_and_paragraph():
    meta, body = parse_frontmatter('---\ntitle: "Hello"\nsidebar_position: 2\n---\n# H\n\nFirst [link](x) *para*.\nMore.\n\nSecond.')
    assert meta == {"title": "Hello", "sidebar_position": "2"}
    assert first_paragraph(body) == "First link para. More."


def test_first_paragraph_skips_code_and_lists():
    assert first_paragraph("# T\n```\ncode\n```\n- item\n\nReal text here.") == "Real text here."


def test_clean_mdx_keeps_code():
    src = "import X from 'y';\n\n<Tabs>\nText\n</Tabs>\n<Note />\n{/* hidden */}\n```jsx\n<Tabs>keep</Tabs>\n```\n"
    out = clean_body(src, mdx=True)
    assert "import" not in out and "hidden" not in out and "<Note" not in out
    assert "Text" in out and "<Tabs>keep</Tabs>" in out


def test_humanize_and_tokens():
    assert humanize("01-getting-started") == "Getting started"
    assert humanize("api") == "API"
    assert estimate_tokens("abcd" * 10) == 10
    assert estimate_tokens("\u4f60\u597d") == 2


def test_load_pages_order_drafts_filters():
    pages = load_pages(DOCS)
    paths = [str(p.path) for p in pages]
    assert paths[0] == "index.md"
    assert "guide/wip.md" not in paths
    assert paths.index("guide/01-install.md") < paths.index("guide/02-configure.mdx")
    assert "guide/wip.md" in [str(p.path) for p in load_pages(DOCS, include_drafts=True)]
    assert [str(p.path) for p in load_pages(DOCS, include=["guide/**"])] == ["guide/01-install.md", "guide/02-configure.mdx"]
    assert all(not str(p.path).startswith("blog") for p in load_pages(DOCS, exclude=["blog/**"]))


def test_page_url_styles():
    p = PurePosixPath("guide/index.mdx")
    assert page_url(p) == "guide/index.md"
    assert page_url(p, "https://d.io/", "html") == "https://d.io/guide/index.html"
    assert page_url(p, "https://d.io", "clean") == "https://d.io/guide/"


def test_build_txt_sections_and_optional():
    pages = load_pages(DOCS)
    txt = build_llms_txt(pages, "Acme", "Summary.", base_url="https://d.io", optional=["blog/**"])
    assert txt.startswith("# Acme\n\n> Summary.\n")
    assert "## Guide" in txt and "## API" in txt
    assert txt.rstrip().splitlines()[-1].startswith("- [Launch notes](https://d.io/blog/2026-launch.md)")
    assert "## Optional" in txt
    assert [pr for pr in check_text(txt, DOCS, "https://d.io") if pr.level == "error"] == []


def test_build_full_single_h1():
    full = build_llms_full(load_pages(DOCS), "Acme")
    assert sum(1 for l in full.splitlines() if l.startswith("# ")) == 1
    assert "<!-- source: guide/02-configure.md -->" in full
    assert "import Tabs" not in full


def test_check_finds_problems():
    bad = "Intro\n# A\n# B\n### deep\n## S\n- not a link\n- [x](missing.md)\n- [x](missing.md)\n"
    probs = check_text(bad, DOCS)
    msgs = " | ".join(p.message for p in probs)
    for frag in ("must start with an H1", "only one H1", "H2", "must be '- [name](url)'", "not found", "duplicate"):
        assert frag in msgs


def test_cli_build_check_stats(tmp_path, capsys):
    assert main(["build", str(DOCS), "--name", "Acme", "--out", str(tmp_path), "--optional", "blog/**"]) == 0
    assert (tmp_path / "llms.txt").exists() and (tmp_path / "llms-full.txt").exists()
    assert main(["check", str(tmp_path / "llms.txt"), "--root", str(DOCS)]) == 0
    assert main(["stats", str(DOCS)]) == 0
    assert "pages, ~" in capsys.readouterr().out
    assert main(["build", str(DOCS), "--out", str(tmp_path), "--max-tokens", "10"]) == 1


def test_cli_empty_folder(tmp_path):
    assert main(["build", str(tmp_path), "--out", str(tmp_path)]) == 1


def test_build_takes_summary_from_index_page(tmp_path, capsys):
    from llmstxt_kit.check import check_text
    out = tmp_path / "out"
    assert main(["build", str(DOCS), "--name", "Acme CLI", "--out", str(out), "--no-full"]) == 0
    txt = (out / "llms.txt").read_text(encoding="utf-8")
    assert "> Acme CLI turns CSV exports into clean reports." in txt
    assert "summary from index.md" in capsys.readouterr().out
    assert [p for p in check_text(txt, DOCS, "") if "summary" in p.message] == []


def test_mdx_links_are_rewritten_to_md():
    from pathlib import PurePosixPath
    assert page_url(PurePosixPath("guide/setup.mdx")) == "guide/setup.md"
