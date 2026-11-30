> **Want ChatGPT, Claude, Cursor and other AI tools to read your docs correctly? Start here.**
> Turn a local Markdown/MDX docs folder into a valid `llms.txt` and `llms-full.txt` in one command: offline, no API key, no crawler.

<div align="center">

# llmstxt-kit

**Build, measure and validate `llms.txt` straight from your docs source.**

[![CI](https://github.com/purkat0301-sys/llmstxt-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/purkat0301-sys/llmstxt-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)
[![Dependencies: 0 on Python 3.11+](https://img.shields.io/badge/dependencies-0%20on%203.11%2B-brightgreen.svg)](pyproject.toml)

<img src="docs/demo.png" alt="llmstxt-kit building llms.txt from the example docs folder" width="900">

<sub>Real output on <a href="examples/docs">examples/docs</a>.</sub>

</div>

---

## Why

[`llms.txt`](https://llmstxt.org) is a small Markdown file at the root of your site that tells language models what your project is and where the important pages are. `llms-full.txt` is the whole documentation in one file.

Most generators crawl your **live website** and need a paid API key. That is slow, it picks up navigation and cookie banners, and it cannot run in CI before you deploy.
Your docs already exist as clean Markdown in your repository, so build from that.

## Features

- 📁 **Reads your docs folder**: `.md`, `.mdx`, `.markdown`; works with Docusaurus, MkDocs, VitePress, Starlight, Nextra or plain folders
- 🏷️ **Smart titles and summaries** from frontmatter (`title`, `description`) or the first heading and paragraph
- 🗂️ **Sections from folders**, ordered by `sidebar_position` / `nav_order` / `weight`, with `index.md` first
- ⚙️ **`llmstxt.toml` settings file**: your own section titles and order, project name, summary and options in one committed file
- 🧽 **MDX clean-up**: removes `import`/`export` lines, JSX components and comments, but never touches code blocks
- ⭐ **`## Optional` section** for pages AI tools may skip (`--optional 'blog/**'`)
- 🎯 **Include / exclude globs** and draft skipping (`draft: true`)
- 🔗 **Link styles**: keep `.md`, `.html`, or clean URLs, with any `--base-url`
- 📏 **Token estimates** per page and total, plus a `--max-tokens` budget that fails CI
- ✅ **`check`** validates any `llms.txt` against the format and verifies links point to real files
- 🪶 No dependencies on Python 3.11+ (`tomli` on 3.10), runs offline in seconds

## Quick start

```bash
pip install git+https://github.com/purkat0301-sys/llmstxt-kit
llmstxt-kit build docs --name "My Project" --base-url https://docs.example.com --out static
llmstxt-kit check static/llms.txt --root docs --base-url https://docs.example.com
```

Put the two files where your site serves its root (for example `static/` or `public/`).

## How it works

```mermaid
flowchart LR
    A[docs/**/*.md, *.mdx] --> B[frontmatter + first heading/paragraph]
    B --> C[clean MDX, skip drafts,<br/>apply include/exclude]
    C --> D[group by folder,<br/>sort by position]
    D --> E[llms.txt<br/>links + one-line notes]
    D --> F[llms-full.txt<br/>all pages, one H1]
    E --> G[check: format + links]
```

| Command | What it does |
|---|---|
| `llmstxt-kit build DOCS` | Write `llms.txt` and `llms-full.txt` (`--no-full` to skip the second) |
| `llmstxt-kit stats DOCS` | Largest pages by estimated tokens, to decide what goes under Optional |
| `llmstxt-kit check FILE` | Validate structure (single H1, summary, H2 sections, `- [name](url): notes` items, duplicates) and, with `--root`, link targets |

- **Summary line**: without `--summary`, `build` uses the `description` of your root `index.md` / `README.md` (frontmatter or first paragraph), so the Quick start above passes `check` with 0 warnings. If there is no such description, `build` says so and `check` will warn.
- **`.mdx` links**: with the default `--url-style md`, a page `guide/setup.mdx` is linked as `guide/setup.md`, because llms.txt is meant to point at Markdown. Make sure your site serves those `.md` files, or use `--url-style html` (`guide/setup.html`) or `--url-style clean` (`guide/setup`) to link to the rendered pages.

## Settings file

Put `llmstxt.toml` in your docs folder (or pass `--config`) to keep options in the repo and name your own sections:

```toml
name = "Acme CLI"
base_url = "https://docs.example.com"
optional = ["blog/**"]

[[sections]]
title = "Start here"
pages = ["index.md", "guide/01-install.md"]

[[sections]]
title = "Reference"
pages = ["api/**", "guide/**"]
```

- Sections appear in the order written; pages inside follow the order of the globs. Pages that match no section keep their folder section.
- Also supported: `summary`, `details`, `url_style`, `include`, `exclude`, `drafts`, `max_tokens`. Unknown keys are an error, not silently ignored.
- Command-line options win over the file; `--no-config` ignores it. Full example: [examples/llmstxt.toml](examples/llmstxt.toml).

## Use it in CI

```yaml
- run: pip install git+https://github.com/purkat0301-sys/llmstxt-kit
- run: llmstxt-kit build docs --name "My Project" --base-url https://docs.example.com --out static --max-tokens 200000
```

## Compared with crawler-based generators

Inspired by [firecrawl/llmstxt-generator](https://github.com/firecrawl/llmstxt-generator) and the requests in its tracker: running on a local repo ([#7](https://github.com/firecrawl/llmstxt-generator/issues/7)), restricting to a folder ([#5](https://github.com/firecrawl/llmstxt-generator/issues/5)) and token counts ([#1](https://github.com/firecrawl/llmstxt-generator/issues/1)). The code here is written from scratch.

| | llmstxt-kit | firecrawl/llmstxt-generator |
|---|---|---|
| Input | Local Markdown / MDX source | Live website (crawl) |
| API key needed | ❌ no | ✅ Firecrawl key |
| Works before deploy / in CI | ✅ | ❌ site must be live |
| Restrict to folders | ✅ `--include` / `--exclude` | requested in #5 |
| Token estimate | ✅ per page + total + budget | requested in #1 |
| `## Optional` section | ✅ | see project |
| Validator for existing files | ✅ `check` | see project |
| Summaries | from your frontmatter / first paragraph | LLM-written |
| Sites without Markdown source | ❌ | ✅ |

Status of the firecrawl feature requests is as of 2026-11-29. If you do not have Markdown source (for example a CMS site), a crawler is the right tool.

## FAQ

**Does it use an LLM?** No. Titles and notes come from your own frontmatter and text, so output is deterministic and free.

**How exact are token counts?** They are estimates (about 4 characters per token, 1 per CJK character). Good for budgets, not billing.

**Where do I put the files?** At the web root: `https://your-site/llms.txt` and `https://your-site/llms-full.txt`.

## Limitations

- Frontmatter parsing covers simple `key: value` lines, not nested YAML.
- reStructuredText and AsciiDoc are not supported yet.
- Not on PyPI yet; install from GitHub.

## Roadmap

See [ROADMAP.md](ROADMAP.md): per-page `.md` mirrors, `check --online`, `.rst` support.

## Related tools

By the same author: [envdrift](https://github.com/purkat0301-sys/envdrift) ·
[mcp-preflight](https://github.com/purkat0301-sys/mcp-preflight) ·
[agent-skill-lint](https://github.com/purkat0301-sys/agent-skill-lint)

## Contributing

Issues and pull requests are welcome. `pip install -e '.[dev]' && pytest`. Add example docs under `examples/` for new framework quirks.

## License

[MIT](LICENSE)
