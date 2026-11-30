# Changelog

## Unreleased

## 0.2.0 - 2026-11-30

### Added
- `llmstxt.toml` settings file for `build` and `stats`: `name`, `summary`, `details` (a paragraph under the summary), `base_url`, `url_style`, `optional`, `include`, `exclude`, `drafts`, `max_tokens`.
- Custom sections: `[[sections]]` tables with a `title` and `pages` globs set the section titles and their order. A page goes to the first section that matches it, in the order its globs are listed; other pages keep their folder section after the custom ones. `llms-full.txt` follows the same order. A section that matches no page is reported.
- The file is read from `--config PATH`, else `llmstxt.toml` in the docs folder, else in the current folder; `--no-config` ignores it. Command-line options win over the file; glob lists from both are combined.
- Invalid settings (unknown keys, wrong types, headings inside `details`, a section named `Optional`, duplicate titles) stop the build with exit code 2 and say which key is wrong.
- Example `examples/llmstxt.toml`; 21 new tests (32 in total).

### Changed
- Python 3.10 now needs one dependency, `tomli`, to read the settings file; Python 3.11+ still has no dependencies.
- CI: GitHub Actions are pinned to commit SHAs, and third-party Python packages are installed with `constraints-ci.txt` (exact versions, regenerated with `uv pip compile`). No code change.

## 0.1.1 - 2026-11-29

### Changed
- `build` without `--summary` now uses the root index page's description, so the README Quick start passes `check` with 0 warnings.
- README documents how `.mdx` pages are linked (`.md` by default, or `--url-style html|clean`).

## 0.1.0 - 2026-11-29

### Added
- `build`: llms.txt and llms-full.txt from Markdown / MDX folders, sections from folders, ordering keys, MDX clean-up, drafts, include/exclude, Optional section, link styles, base URL, `--max-tokens`.
- `stats`: per-page token estimates.
- `check`: format validation and local link verification.
- Example docs and 11 tests.
