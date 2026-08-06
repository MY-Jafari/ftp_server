"""Tests for platform detection and Windows admin/elevation helpers."""

import ctypes

import pytest


class TestDetectPlatform:
    @pytest.mark.parametrize("sys_platform,expected", [
        ("linux", "linux"),
        ("linux2", "linux"),
        ("win32", "windows"),
        # detect_platform only maps win32-prefixed platforms to Windows;
        # cygwin Python reports "other" (the bash launcher handles cygwin).
        ("cygwin", "other"),
        ("darwin", "other"),
        ("freebsd11", "other"),
    ])
    def test_detection(self, gui, monkeypatch, sys_platform, expected):
        monkeypatch.setattr(gui.sys, "platform", sys_platform)
        assert gui.detect_platform() == expected


class TestIsAdminWindows:
    def test_non_windows_always_admin(self, gui, monkeypatch):
        monkeypatch.setattr(gui.sys, "platform", "linux")
        assert gui.is_admin_windows() is True

    def test_windows_admin_true(self, gui, monkeypatch):
        if not hasattr(ctypes, "windll"):
            pytest.skip("Windows only")
        monkeypatch.setattr(gui.sys, "platform", "win32")
        monkeypatch.setattr(ctypes.windll.shell32, "IsUserAnAdmin", lambda: True)
        assert gui.is_admin_windows() is True

    def test_windows_non_admin(self, gui, monkeypatch):
        if not hasattr(ctypes, "windll"):
            pytest.skip("Windows only")
        monkeypatch.setattr(gui.sys, "platform", "win32")
        monkeypatch.setattr(ctypes.windll.shell32, "IsUserAnAdmin", lambda: False)
        assert gui.is_admin_windows() is False

    def test_exception_defaults_to_admin(self, gui, monkeypatch):
        if not hasattr(ctypes, "windll"):
            pytest.skip("Windows only")
        monkeypatch.setattr(gui.sys, "platform", "win32")

        def boom():
            raise RuntimeError("ctypes unavailable")
        monkeypatch.setattr(ctypes.windll.shell32, "IsUserAnAdmin", boom)
        assert gui.is_admin_windows() is True


class TestElevateWindows:
    def test_launches_runas_powershell(self, gui, monkeypatch):
        if not hasattr(ctypes, "windll"):
            pytest.skip("Windows only")
        captured = {}

        def fake_shell_execute(*args):
            captured["args"] = args
            return 42

        monkeypatch.setattr(ctypes.windll.shell32, "ShellExecuteW", fake_shell_execute)
        gui.elevate_windows(["powershell.exe", "-File", "C:/x.ps1", "-User", "alice"])
        args = captured["args"]
        assert args[0] is None
        assert args[1] == "runas"                      # UAC verb
        assert args[2] == "powershell.exe"
        assert "-File" in args[3] and "alice" in args[3]
        assert args[4] is None
        assert args[5] == 1                            # SW_SHOWNORMAL console

    def test_arguments_are_quoted(self, gui, monkeypatch):
        if not hasattr(ctypes, "windll"):
            pytest.skip("Windows only")
        captured = {}

        def fake_shell_execute(*args):
            captured["args"] = args
            return 42

        monkeypatch.setattr(ctypes.windll.shell32, "ShellExecuteW", fake_shell_execute)
        gui.elevate_windows(["powershell.exe", "-User", "user with space", '-pw "x"'])
        quoted = captured["args"][3]
        assert '"user with space"' in quoted
        assert '\\"' in quoted                          # inner quotes escaped
