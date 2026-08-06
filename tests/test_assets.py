"""Tests for the GUI QSS image assets (checkmark, spinbox arrows).

The PyQt5 UI styles checkboxes and spinboxes via tiny PNG assets shipped in
``assets/``; if they go missing the rendered controls silently degrade, so
their presence, validity and the QSS wiring are pinned down here.
"""

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "assets"
REQUIRED = {"check.png", "arrow-up.png", "arrow-down.png"}


class TestAssetFiles:
    def test_all_required_assets_present(self):
        missing = REQUIRED - {p.name for p in ASSET_DIR.iterdir()}
        assert not missing, "missing assets: %s" % sorted(missing)

    @pytest.mark.parametrize("name", sorted(REQUIRED))
    def test_asset_is_a_valid_png(self, name):
        data = (ASSET_DIR / name).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG: %s" % name

    def test_assets_are_tiny(self):
        for name in REQUIRED:
            assert (ASSET_DIR / name).stat().st_size < 2000, name


class TestAssetUrl:
    def test_asset_url_absolute_with_forward_slashes(self, gui, monkeypatch):
        """Windows backslashes must become forward slashes for QSS url()."""
        monkeypatch.setattr(gui, "SCRIPT_DIR", r"C:\proj dir")
        assert gui._asset_url("check.png") == "C:/proj dir/assets/check.png"

    def test_asset_url_resolves_on_disk(self, gui):
        assert os.path.isfile(gui._asset_url("check.png"))
        assert os.path.isfile(gui._asset_url("arrow-up.png"))
        assert os.path.isfile(gui._asset_url("arrow-down.png"))


class TestStylesheetReferences:
    def test_stylesheet_embeds_all_asset_urls(self, app):
        css = app.styleSheet()
        for name in sorted(REQUIRED):
            assert ("assets/%s" % name) in css, "QSS missing asset: %s" % name
