"""Tests for ``build_command`` — the command-line construction layer.

Covers: Linux vs Windows flag mapping, defaults when options are absent,
the dry-run / uninstall / yes flags, privilege elevation decisions on Linux,
missing backend scripts, and unsupported platforms.
"""

import pytest


def _opts(**overrides):
    opts = {
        "user": None, "password": None, "ftps": False, "sftp": False,
        "virtual_users": False, "ipv6": False,
        "control_port": 21, "pasv_min": 30000, "pasv_max": 31000,
        "dry_run": False, "uninstall": False, "yes": False,
    }
    opts.update(overrides)
    return opts


# ---------------------------------------------------------------------------
# Linux
# ---------------------------------------------------------------------------

class TestLinuxCommand:
    def test_minimal_command_shape(self, gui):
        cmd, display = gui.build_command("linux", _opts(user="alice", password="pw"))
        assert cmd[0] == "bash"
        assert gui.LINUX_SCRIPT in cmd
        assert cmd == ["bash", gui.LINUX_SCRIPT, "--user", "alice",
                       "--control-port", "21", "--pasv-min", "30000", "--pasv-max", "31000"]
        assert display == "bash '%s' --user alice --control-port 21 --pasv-min 30000 --pasv-max 31000" % gui.LINUX_SCRIPT

    def test_script_path_always_quoted_in_display(self, gui, monkeypatch):
        """The backend script path must be single-quoted in the displayed
        command even when the current path has no special characters — the
        project may be cloned under a path with spaces later, and an unquoted
        copy-paste would then break."""
        import shlex
        # A path that the safe-regex would otherwise leave unquoted.
        monkeypatch.setattr(gui, "LINUX_SCRIPT", "/opt/ftp-server/ftp-server-linux.sh")
        monkeypatch.setattr(gui.os.path, "isfile", lambda p: True)
        cmd, display = gui.build_command("linux", _opts(user="alice", password="pw"))
        assert "'%s'" % gui.LINUX_SCRIPT in display
        parsed = shlex.split(display)
        assert parsed[1] == gui.LINUX_SCRIPT

    def test_script_path_quoted_when_path_has_spaces(self, gui, monkeypatch):
        """Real-world safety: a repo cloned under 'My Projects' must quote."""
        import shlex
        monkeypatch.setattr(gui, "LINUX_SCRIPT",
                            "/home/user/My Projects/ftp-server/ftp-server-linux.sh")
        monkeypatch.setattr(gui.os.path, "isfile", lambda p: True)
        cmd, display = gui.build_command("linux", _opts(user="alice", password="pw"))
        parsed = shlex.split(display)
        assert parsed[1] == gui.LINUX_SCRIPT
        assert "My Projects" in display

    def test_password_never_on_command_line(self, gui):
        """The GUI must not emit --password: it would be visible in ps/proc."""
        cmd, display = gui.build_command("linux", _opts(user="alice", password="pw"))
        assert "--password" not in cmd
        assert "pw" not in cmd and "pw" not in display

    def test_sftp_flag_mapped(self, gui):
        cmd, _ = gui.build_command("linux", _opts(user="alice", sftp=True))
        assert "--sftp" in cmd

    def test_all_flags_mapped(self, gui):
        cmd, _ = gui.build_command("linux", _opts(
            user="bob", password="x", ftps=True, sftp=True,
            virtual_users=True, ipv6=True,
            control_port=2121, pasv_min=40000, pasv_max=41000,
            dry_run=True, uninstall=True, yes=True))
        assert "--user" in cmd and "bob" in cmd
        assert "--password" not in cmd
        assert "--ftps" in cmd
        assert "--sftp" in cmd
        assert "--virtual-users" in cmd
        assert "--ipv6" in cmd
        assert "--control-port" in cmd and "2121" in cmd
        assert "--pasv-min" in cmd and "40000" in cmd
        assert "--pasv-max" in cmd and "41000" in cmd
        assert "--dry-run" in cmd
        assert "--uninstall" in cmd
        assert "--yes" in cmd

    def test_defaults_applied_when_keys_missing(self, gui):
        cmd, _ = gui.build_command("linux", {})
        for value in ("21", "30000", "31000"):
            assert value in cmd
        assert "--user" not in cmd
        assert "--ftps" not in cmd

    def test_empty_user_password_omitted(self, gui):
        cmd, _ = gui.build_command("linux", _opts(user="", password=""))
        assert "--user" not in cmd
        assert "--password" not in cmd

    def test_missing_script_returns_error(self, gui, monkeypatch):
        monkeypatch.setattr(gui, "LINUX_SCRIPT", "/nonexistent/ftp-server-linux.sh")
        cmd, err = gui.build_command("linux", _opts(user="a", password="b"))
        assert cmd is None
        assert "Not found" in err

    def test_unsupported_platform(self, gui):
        cmd, err = gui.build_command("macos", _opts())
        assert cmd is None
        assert "Unsupported platform" in err

    @pytest.mark.parametrize("geteuid,has_pkexec,expected_prefix", [
        (0, True, "bash"),          # root -> no elevation
        (1000, True, "pkexec"),     # non-root + pkexec -> elevate
        (1000, False, None),        # non-root, no pkexec -> error
    ])
    def test_elevation_decisions(self, gui, monkeypatch, geteuid, has_pkexec, expected_prefix):
        # os.geteuid may not exist on some platforms; raising=False creates it.
        monkeypatch.setattr(gui.os, "geteuid", lambda: geteuid, raising=False)
        monkeypatch.setattr(gui.shutil, "which", lambda name: "/usr/bin/pkexec" if has_pkexec and name == "pkexec" else None)
        cmd, err = gui.build_command("linux", _opts(user="a", password="b"))
        if expected_prefix is None:
            assert cmd is None
            assert "root privileges" in err
        else:
            assert cmd[0] == expected_prefix

    def test_uninstall_never_auto_elevates(self, gui, monkeypatch):
        monkeypatch.setattr(gui.os, "geteuid", lambda: 1000, raising=False)
        monkeypatch.setattr(gui.shutil, "which", lambda name: "/usr/bin/pkexec")
        cmd, err = gui.build_command("linux", _opts(user="a", password="b", uninstall=True))
        assert cmd is None
        assert "root privileges" in err

    def test_dry_run_does_not_elevate(self, gui, monkeypatch):
        monkeypatch.setattr(gui.os, "geteuid", lambda: 1000, raising=False)
        monkeypatch.setattr(gui.shutil, "which", lambda name: "/usr/bin/pkexec")
        cmd, _ = gui.build_command("linux", _opts(user="a", password="b", dry_run=True))
        assert cmd[0] == "bash"


# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------

class TestWindowsCommand:
    def test_minimal_command_shape(self, gui):
        cmd, display = gui.build_command("windows", _opts(user="alice", password="pw"))
        assert cmd[0] == "powershell.exe"
        assert cmd[1:4] == ["-NoProfile", "-ExecutionPolicy", "Bypass"]
        assert gui.WINDOWS_SCRIPT in cmd
        assert "-User" in cmd and "alice" in cmd
        assert "-Password" not in cmd
        assert "pw" not in cmd and "pw" not in display
        assert "-ControlPort" in cmd and "21" in cmd
        assert "-PasvMinPort" in cmd and "30000" in cmd
        assert "-PasvMaxPort" in cmd and "31000" in cmd
        assert "'%s'" % gui.WINDOWS_SCRIPT in display

    def test_windows_script_path_quoted_in_display(self, gui, monkeypatch):
        """Windows backend path (often under 'Program Files') must be quoted
        in the display command regardless of the safe-regex result."""
        import shlex
        monkeypatch.setattr(gui, "WINDOWS_SCRIPT",
                            r"C:\Program Files\ftp-server\ftp-server-windows.ps1")
        monkeypatch.setattr(gui.os.path, "isfile", lambda p: True)
        cmd, display = gui.build_command("windows", _opts(user="alice", password="pw"))
        assert "'%s'" % gui.WINDOWS_SCRIPT in display
        parsed = shlex.split(display)
        assert parsed[parsed.index("-File") + 1] == gui.WINDOWS_SCRIPT

    def test_all_flags_mapped(self, gui):
        cmd, _ = gui.build_command("windows", _opts(
            user="bob", password="x", ftps=True,
            control_port=2121, pasv_min=40000, pasv_max=41000,
            dry_run=True, uninstall=True, yes=True))
        assert "-EnableFTPS" in cmd
        assert "-Password" not in cmd
        assert "-DryRun" in cmd
        assert "-Uninstall" in cmd
        assert "-Yes" in cmd
        assert "-ControlPort" in cmd and "2121" in cmd
        assert "-PasvMinPort" in cmd and "40000" in cmd
        assert "-PasvMaxPort" in cmd and "41000" in cmd

    def test_empty_user_password_omitted(self, gui):
        """Falsy user/password must not map to -User/-Password args."""
        cmd, _ = gui.build_command("windows", {})
        assert "-User" not in cmd
        assert "-Password" not in cmd
        assert "-ControlPort" in cmd and "21" in cmd

    def test_sftp_flag_mapped(self, gui):
        """SFTP works on Windows too (OpenSSH Server backend)."""
        cmd, _ = gui.build_command("windows", _opts(user="a", password="b", sftp=True))
        assert "-Sftp" in cmd

    def test_linux_only_flags_ignored(self, gui):
        """virtual_users / ipv6 are Linux-only and must not map to Windows args."""
        cmd, _ = gui.build_command("windows", _opts(user="a", password="b",
                                                    virtual_users=True, ipv6=True))
        assert "--virtual-users" not in cmd
        assert "--ipv6" not in cmd
        assert "-Sftp" not in cmd          # sftp not set here
        assert "-EnableFTPS" not in cmd    # ftps not set here

    def test_missing_script_returns_error(self, gui, monkeypatch):
        monkeypatch.setattr(gui, "WINDOWS_SCRIPT", "/nonexistent/ftp-server-windows.ps1")
        cmd, err = gui.build_command("windows", _opts(user="a", password="b"))
        assert cmd is None
        assert "Not found" in err

    def test_argv_is_a_list(self, gui):
        """Execution must use an argv list — never a single shell string."""
        cmd, _ = gui.build_command("windows", _opts(user="a", password="b"))
        assert isinstance(cmd, list)
        assert all(isinstance(part, str) for part in cmd)
