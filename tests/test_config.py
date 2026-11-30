from pathlib import Path

import pytest

from llmstxt_kit.build import build_llms_full, build_llms_txt, group_pages
from llmstxt_kit.check import check_text
from llmstxt_kit.cli import main
from llmstxt_kit.config import ConfigError, load_config, parse_config
from llmstxt_kit.docs import load_pages

ROOT = Path(__file__).resolve().parents[1] / "examples"
DOCS = ROOT / "docs"


def test_parse_full_config():
    cfg = parse_config((ROOT / "llmstxt.toml").read_text(encoding="utf-8"))
    assert cfg.name == "Acme CLI" and cfg.base_url == "https://docs.example.com"
    assert cfg.optional == ["blog/**"]
    assert [(s.title, s.pages) for s in cfg.sections] == [
        ("Start here", ["index.md", "guide/01-install.md"]), ("Reference", ["api/**", "guide/**"])]


@pytest.mark.parametrize("text, frag", [
    ("nam = 'x'", "unknown key"),
    ("url_style = 'pdf'", "url_style"),
    ("max_tokens = -1", "max_tokens"),
    ("drafts = 'yes'", "drafts"),
    ("details = '## Extra'", "headings"),
    ("[[sections]]\ntitle = 'A'", "at least one glob"),
    ("[[sections]]\npages = ['a/**']", "'title' is required"),
    ("[[sections]]\ntitle = 'Optional'\npages = ['a/**']", "reserved"),
    ("[[sections]]\ntitle = 'A'\npages = ['x']\n[[sections]]\ntitle = 'a'\npages = ['y']", "duplicate"),
    ("[[sections]]\ntitle = 'A'\npages = ['x']\nsort = 1", "unknown key"),
    ("name = ", "not valid TOML"),
])
def test_bad_configs_are_rejected_with_a_reason(text, frag):
    with pytest.raises(ConfigError, match=frag):
        parse_config(text)


def test_custom_sections_order_and_glob_priority():
    pages = load_pages(DOCS)
    groups = group_pages(pages, ["blog/**"], [("Start here", ["guide/01-install.md", "index.md"]),
                                              ("Reference", ["api/**", "guide/**"])])
    titles = [t for t, _ in groups]
    assert titles == ["Start here", "Reference", "Optional"]
    start = [str(p.path) for p in groups[0][1]]
    assert start == ["guide/01-install.md", "index.md"]  # glob order, not folder order
    assert [str(p.path) for p in groups[1][1]] == ["api/report.md", "guide/02-configure.mdx"]


def test_unmatched_pages_keep_folder_sections():
    pages = load_pages(DOCS)
    groups = dict(group_pages(pages, [], [("Install", ["guide/01-install.md"])]))
    assert [str(p.path) for p in groups["Install"]] == ["guide/01-install.md"]
    assert [str(p.path) for p in groups["Guide"]] == ["guide/02-configure.mdx"]
    assert "API" in groups and "Blog" in groups


def test_custom_title_equal_to_folder_title_merges():
    pages = load_pages(DOCS)
    groups = group_pages(pages, [], [("Guide", ["api/**"])])
    guide = dict(groups)["Guide"]
    assert [str(p.path) for p in guide][0] == "api/report.md" and len(guide) == 3
    assert [t for t, _ in groups].count("Guide") == 1


def test_details_line_and_full_file_follow_sections():
    pages = load_pages(DOCS)
    custom = [("Reference", ["api/**"])]
    txt = build_llms_txt(pages, "Acme", "Sum.", "More detail.", sections=custom)
    assert txt.startswith("# Acme\n\n> Sum.\n\nMore detail.\n\n## Reference\n")
    assert [p for p in check_text(txt, DOCS) if p.level == "error"] == []
    full = build_llms_full(pages, "Acme", sections=custom)
    assert full.index("source: api/report.md") < full.index("source: index.md")


def test_cli_uses_config_and_flags_win(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["build", str(DOCS), "--config", str(ROOT / "llmstxt.toml"), "--out", str(out)]) == 0
    txt = (out / "llms.txt").read_text(encoding="utf-8")
    assert txt.startswith("# Acme CLI\n")
    assert "## Start here" in txt and "## Reference" in txt and "## Optional" in txt
    assert "(https://docs.example.com/index.md)" in txt
    assert "settings from" in capsys.readouterr().out
    assert main(["check", str(out / "llms.txt"), "--root", str(DOCS), "--base-url", "https://docs.example.com"]) == 0
    assert main(["build", str(DOCS), "--config", str(ROOT / "llmstxt.toml"), "--out", str(out),
                 "--name", "Other", "--base-url", "", "--url-style", "html"]) == 0
    txt = (out / "llms.txt").read_text(encoding="utf-8")
    assert txt.startswith("# Other\n") and "(index.html)" in txt


def test_config_found_in_docs_folder_and_no_config(tmp_path, capsys):
    docs = tmp_path / "docs"
    (docs / "a").mkdir(parents=True)
    (docs / "index.md").write_text("# Home\n\nHello.\n", encoding="utf-8")
    (docs / "a" / "x.md").write_text("# X\n\nX page.\n", encoding="utf-8")
    (docs / "llmstxt.toml").write_text("name = 'Proj'\n[[sections]]\ntitle = 'Core'\npages = ['a/**']\n"
                                       "[[sections]]\ntitle = 'Nothing'\npages = ['zzz/**']\n", encoding="utf-8")
    out = tmp_path / "out"
    assert main(["build", str(docs), "--out", str(out), "--no-full"]) == 0
    txt = (out / "llms.txt").read_text(encoding="utf-8")
    assert txt.startswith("# Proj\n") and "## Core\n\n- [X](a/x.md)" in txt
    assert "section 'Nothing' in the config matched no page" in capsys.readouterr().err
    assert main(["build", str(docs), "--out", str(out), "--no-full", "--no-config"]) == 0
    assert "## Core" not in (out / "llms.txt").read_text(encoding="utf-8")


def test_bad_config_exits_2(tmp_path, capsys):
    bad = tmp_path / "c.toml"
    bad.write_text("url_style = 'pdf'\n", encoding="utf-8")
    assert main(["build", str(DOCS), "--config", str(bad), "--out", str(tmp_path)]) == 2
    assert "url_style" in capsys.readouterr().err
    assert main(["build", str(DOCS), "--config", str(tmp_path / "missing.toml"), "--out", str(tmp_path)]) == 2
    with pytest.raises(ConfigError):
        load_config(DOCS, tmp_path / "missing.toml")
