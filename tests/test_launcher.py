"""Tests for the ``ftp-server`` cross-platform launcher (bash).

``--help`` paths flow through the launcher into the backend and exit before
any system change, so they are exercised for real. Static tests cover the
Linux→Windows flag translation table.
"""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "ftp-server"
SOURCE = LAUNCHER.read_text(encoding="utf-8")


def run_launcher(bash_exe, args, timeout=90):
    return subprocess.run([bash_exe, str(LAUNCHER)] + args,
                          capture_output=True, text=True, timeout=timeout,
                          cwd=ROOT)


class TestStaticTranslation:
    """Every Linux-style flag the GUI/CLI can emit must be translated."""

    TRANSLATIONS = {
        "--user": "-User",
        "--password": "-Password",
        "--ftps": "-EnableFTPS",
        "--sftp": "-Sftp",
        "--dry-run": "-DryRun",
        "--uninstall": "-Uninstall",
        "--yes": "-Yes",
        "--config": "-ConfigFile",
        "--control-port": "-ControlPort",
        "--pasv-min": "-PasvMinPort",
        "--pasv-max": "-PasvMaxPort",
        "--help": "-Help",
    }

    @pytest.mark.parametrize("linux_flag,windows_flag", TRANSLATIONS.items())
    def test_flag_is_translated(self, linux_flag, windows_flag):
        assert linux_flag in SOURCE
        assert 'win_args+=("%s")' % windows_flag in SOURCE

    def test_short_flags_translated(self):
        assert 'win_args+=("-User")' in SOURCE
        assert 'win_args+=("-Password")' in SOURCE

    def test_linux_only_flags_are_warned(self):
        assert "--virtual-users|--ipv6" in SOURCE
        assert "Linux-only" in SOURCE

    def test_gui_flag_detected(self):
        assert "--gui" in SOURCE
        assert "ftp-server-gui.py" in SOURCE


class TestRuntime:
    def test_help_runs_to_completion(self, bash_exe):
        result = run_launcher(bash_exe, ["--help"])
        assert result.returncode == 0, result.stdout + result.stderr
        assert "USAGE" in result.stdout + result.stderr

    def test_linux_only_flag_on_windows_is_ignored_with_note(self, bash_exe):
        # Only the Windows path of the launcher emits this warning; on Linux
        # the flag is consumed silently by the shell script.
        import sys
        if not sys.platform.startswith("win"):
            pytest.skip("Windows launcher behaviour")
        result = run_launcher(bash_exe, ["--virtual-users", "--help"])
        assert result.returncode == 0, result.stdout + result.stderr
        assert "Linux-only" in result.stderr
