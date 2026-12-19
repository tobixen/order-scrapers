"""Optional TOML configuration for per-shop defaults.

Looks at ``~/.config/order-scrapers/config.toml`` (override with
``$ORDER_SCRAPERS_CONFIG``). Every key is optional; command-line flags always
take precedence. Example::

    # Directory for every shop's <shop>-history.jsonl; defaults to
    # $XDG_DATA_HOME/order-scrapers (~/.local/share/order-scrapers).
    data_dir = "~/order-history"

    [aliexpress]
    output = "~/somewhere/else/aliexpress-history.jsonl"

    [decathlon]
    browser = "firefox"
    country = "bg"
"""

from __future__ import annotations

import os
import tomllib
import warnings
from pathlib import Path

ENV_VAR = "ORDER_SCRAPERS_CONFIG"


def _xdg_base(var: str, default: str) -> Path:
    """``$var`` if it holds an absolute path, else ``default``.

    The XDG Base Directory spec says a relative value is invalid and must be
    ignored.
    """
    value = os.environ.get(var)
    if value and Path(value).is_absolute():
        return Path(value)
    return Path(default).expanduser()


def config_path() -> Path:
    override = os.environ.get(ENV_VAR)
    if override:
        return Path(override).expanduser()
    return _xdg_base("XDG_CONFIG_HOME", "~/.config") / "order-scrapers" / "config.toml"


def load_config(path: Path | None = None) -> dict:
    path = path or config_path()
    if not path.exists():
        return {}
    with path.open("rb") as fh:
        return tomllib.load(fh)


def shop_config(shop: str, path: Path | None = None) -> dict:
    """Return the ``[<shop>]`` table from the config (empty dict if absent)."""
    section = load_config(path).get(shop, {})
    return section if isinstance(section, dict) else {}


def data_dir(path: Path | None = None) -> Path:
    """Directory the history files go to unless a shop's ``output`` says otherwise.

    The top-level ``data_dir`` config key, else ``$XDG_DATA_HOME/order-scrapers``
    (``~/.local/share/order-scrapers`` when that is unset or not absolute).
    """
    path = path or config_path()
    cfg = load_config(path)
    for name, section in cfg.items():
        if isinstance(section, dict) and "data_dir" in section:
            warnings.warn(
                f"{path}: data_dir in [{name}] is ignored; it belongs at the top level",
                stacklevel=2,
            )
    value = cfg.get("data_dir")
    if value is not None and not isinstance(value, str):
        raise SystemExit(f"error: {path}: data_dir must be a string, not {type(value).__name__}")
    if value:
        return Path(value).expanduser()
    return _xdg_base("XDG_DATA_HOME", "~/.local/share") / "order-scrapers"


def default_output(shop: str, path: Path | None = None) -> Path:
    """Default history file for ``shop``: ``<data_dir>/<shop>-history.jsonl``."""
    return data_dir(path) / f"{shop}-history.jsonl"


def cfg_path(section: dict, field: str, default: str | Path) -> Path:
    """Resolve a path-valued config field, expanding ``~``; fall back to default."""
    value = section.get(field, default)
    return Path(value).expanduser()
