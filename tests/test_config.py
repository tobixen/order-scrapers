"""Where the history files go when no ``--output`` or per-shop ``output`` is set."""

import argparse
import importlib
from pathlib import Path

import pytest

from order_scrapers import config


@pytest.fixture
def no_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    path = tmp_path / "config.toml"
    monkeypatch.setenv(config.ENV_VAR, str(path))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return path


def test_default_data_dir_is_xdg_data_home(no_config: Path, tmp_path: Path) -> None:
    assert config.data_dir() == tmp_path / "home" / ".local/share/order-scrapers"


def test_default_data_dir_honours_xdg_data_home(
    no_config: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert config.data_dir() == tmp_path / "xdg" / "order-scrapers"


def test_data_dir_from_config(no_config: Path, tmp_path: Path) -> None:
    no_config.write_text('data_dir = "~/accounts"\n\n[lidl]\ncountry = "bg"\n')
    assert config.data_dir() == tmp_path / "home" / "accounts"


def test_default_output_is_shop_file_in_data_dir(no_config: Path, tmp_path: Path) -> None:
    no_config.write_text('data_dir = "~/accounts"\n')
    assert config.default_output("svb24") == tmp_path / "home/accounts/svb24-history.jsonl"


def test_per_shop_output_beats_data_dir(no_config: Path, tmp_path: Path) -> None:
    no_config.write_text('data_dir = "~/accounts"\n\n[lidl]\noutput = "~/x/lidl.jsonl"\n')
    section = config.shop_config("lidl")
    path = config.cfg_path(section, "output", config.default_output("lidl"))
    assert path == tmp_path / "home/x/lidl.jsonl"


def test_relative_xdg_data_home_is_ignored(no_config: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The XDG spec says a relative path in XDG_DATA_HOME is invalid and must be ignored."""
    monkeypatch.setenv("XDG_DATA_HOME", "relative/xdg")
    assert config.data_dir() == tmp_path / "home" / ".local/share/order-scrapers"


def test_relative_xdg_config_home_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(config.ENV_VAR, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", "relative/cfg")
    assert config.config_path() == tmp_path / "home" / ".config/order-scrapers/config.toml"


def test_non_string_data_dir_is_an_error(no_config: Path) -> None:
    no_config.write_text("data_dir = 42\n")
    with pytest.raises(SystemExit, match="data_dir must be a string"):
        config.data_dir()


def test_data_dir_inside_a_shop_table_warns(no_config: Path, tmp_path: Path) -> None:
    no_config.write_text('[lidl]\ndata_dir = "~/accounts"\n')
    with pytest.warns(UserWarning, match=r"data_dir in \[lidl\].*top level"):
        assert config.data_dir() == tmp_path / "home" / ".local/share/order-scrapers"


SHOPS = ["svb24", "decathlon", "aliexpress", "lidl"]


class _Parsed(Exception):
    def __init__(self, parser: argparse.ArgumentParser) -> None:
        self.parser = parser


@pytest.mark.parametrize("shop", SHOPS)
def test_shop_output_default_is_default_output(shop: str, no_config: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each command's ``--output`` default is ``config.default_output(<its own shop>)``."""

    def capture(self: argparse.ArgumentParser, *args: object, **kwargs: object) -> None:
        raise _Parsed(self)

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", capture)
    module = importlib.import_module(f"order_scrapers.{shop}")
    with pytest.raises(_Parsed) as caught:
        module.main()
    assert caught.value.parser.get_default("output") == config.default_output(shop)


@pytest.mark.parametrize("shop", SHOPS)
def test_no_shop_defaults_to_a_personal_directory(shop: str) -> None:
    """The shops' modules carry no hard-coded output directory of their own."""
    module = importlib.import_module(f"order_scrapers.{shop}")
    assert not hasattr(module, "DEFAULT_OUTPUT")
