"""Read llmstxt.toml: project settings and custom sections for `build`."""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - exercised on Python 3.10 in CI
    import tomli as tomllib

CONFIG_NAME = "llmstxt.toml"
URL_STYLES = ("md", "html", "clean")
_KEYS = {"name", "summary", "details", "base_url", "url_style", "optional", "include", "exclude",
         "drafts", "max_tokens", "sections"}


class ConfigError(ValueError):
    pass


@dataclass
class Section:
    title: str
    pages: list[str]  # globs, relative to the docs folder


@dataclass
class Config:
    path: Path | None = None
    name: str = ""
    summary: str = ""
    details: str = ""
    base_url: str = ""
    url_style: str = ""
    optional: list[str] = field(default_factory=list)
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    drafts: bool | None = None
    max_tokens: int = 0
    sections: list[Section] = field(default_factory=list)


def _str_list(data: dict, key: str, where: str) -> list[str]:
    v = data.get(key, [])
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
        raise ConfigError(f"{where}: '{key}' must be a list of non-empty strings")
    return [x.strip() for x in v]


def _str(data: dict, key: str, where: str) -> str:
    v = data.get(key, "")
    if not isinstance(v, str):
        raise ConfigError(f"{where}: '{key}' must be a string")
    return v.strip()


def parse_config(text: str, path: Path | None = None) -> Config:
    where = str(path) if path else CONFIG_NAME
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{where}: not valid TOML ({e})") from None
    unknown = sorted(set(data) - _KEYS)
    if unknown:
        raise ConfigError(f"{where}: unknown key(s) {', '.join(unknown)}; allowed: {', '.join(sorted(_KEYS))}")
    cfg = Config(path=path)
    for key in ("name", "summary", "details", "base_url", "url_style"):
        setattr(cfg, key, _str(data, key, where))
    if any(line.lstrip().startswith("#") for line in cfg.details.splitlines()):
        raise ConfigError(f"{where}: 'details' must not contain headings; llms.txt allows only one H1 and H2 link sections")
    if cfg.url_style and cfg.url_style not in URL_STYLES:
        raise ConfigError(f"{where}: url_style must be one of {', '.join(URL_STYLES)}")
    for key in ("optional", "include", "exclude"):
        setattr(cfg, key, _str_list(data, key, where))
    if "drafts" in data:
        if not isinstance(data["drafts"], bool):
            raise ConfigError(f"{where}: 'drafts' must be true or false")
        cfg.drafts = data["drafts"]
    mt = data.get("max_tokens", 0)
    if isinstance(mt, bool) or not isinstance(mt, int) or mt < 0:
        raise ConfigError(f"{where}: 'max_tokens' must be a whole number >= 0")
    cfg.max_tokens = mt
    raw = data.get("sections", [])
    if not isinstance(raw, list):
        raise ConfigError(f"{where}: use [[sections]] tables for sections")
    seen = set()
    for i, s in enumerate(raw, start=1):
        sw = f"{where}: sections #{i}"
        if not isinstance(s, dict):
            raise ConfigError(f"{sw}: must be a table with 'title' and 'pages'")
        extra = sorted(set(s) - {"title", "pages"})
        if extra:
            raise ConfigError(f"{sw}: unknown key(s) {', '.join(extra)}; allowed: pages, title")
        title = _str(s, "title", sw)
        if not title:
            raise ConfigError(f"{sw}: 'title' is required")
        if title.lower() == "optional":
            raise ConfigError(f"{sw}: 'Optional' is reserved; list those pages under 'optional' instead")
        if title.lower() in seen:
            raise ConfigError(f"{sw}: duplicate section title '{title}'")
        seen.add(title.lower())
        pages = _str_list(s, "pages", sw)
        if not pages:
            raise ConfigError(f"{sw}: 'pages' needs at least one glob, e.g. ['guide/**']")
        cfg.sections.append(Section(title, pages))
    return cfg


def find_config(docs: Path, explicit: Path | None) -> Path | None:
    """--config wins; otherwise llmstxt.toml in the docs folder, then in the current folder."""
    if explicit is not None:
        if not explicit.is_file():
            raise ConfigError(f"{explicit}: config file not found")
        return explicit
    for cand in (Path(docs) / CONFIG_NAME, Path.cwd() / CONFIG_NAME):
        if cand.is_file():
            return cand
    return None


def load_config(docs: Path, explicit: Path | None = None) -> Config:
    path = find_config(docs, explicit)
    if path is None:
        return Config()
    return parse_config(path.read_text(encoding="utf-8"), path)
