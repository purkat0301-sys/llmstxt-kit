# Changelog

## Unreleased

### Changed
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
