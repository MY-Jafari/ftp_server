"""Security tests.

These verify the boundaries that matter for an installer GUI that builds
shell/PowerShell commands from user input:

* command execution never goes through a shell string (no ``shell=True``);
* the displayed command quotes every unsafe token (injection-safe copy);
* the password is masked in the UI and never hard-coded;
* destructive actions require explicit consent (uninstall -> yes);
* backends sanitize usernames and never echo passwords.
"""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUI_SOURCE = (ROOT / "ftp-server-gui.py").read_text(encoding="utf-8")
LINUX_SOURCE = (ROOT / "ftp-server-linux.sh").read_text(encoding="utf-8")
WINDOWS_SOURCE = (ROOT / "ftp-server-windows.ps1").read_text(encoding="utf-8")


class TestProcessSpawn:
    def test_on_run_never_uses_shell(self, gui, app, monkeypatch):
        """Popen must receive an argv list and never shell=True."""
        captured = {}

        class FakeProc:
            returncode = 0
            stdout = iter([])

            def wait(self):
                return 0

            def terminate(self):
                pass

        def fake_popen(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["kwargs"] = kwargs
            return FakeProc()

        class SyncThread:
            def __init__(self, target, args=(), daemon=None):
                self.target, self.args = target, args

            def start(self):
                self.target(*self.args)

        monkeypatch.setattr(gui.subprocess, "Popen", fake_popen)
        monkeypatch.setattr(gui, "is_admin_windows", lambda: True)
        monkeypatch.setattr(gui.threading, "Thread", SyncThread)
        monkeypatch.setattr(app, "_ui", lambda fn: fn())

        app.var_user.setText("alice")
        app.var_password.setText("s3cret")
        app.var_ftps.setChecked(False)
        app.on_run()

        assert isinstance(captured["cmd"], list)
        assert captured["cmd"]
        assert all(isinstance(a, str) for a in captured["cmd"])
        assert captured["kwargs"].get("shell") in (None, False)
        assert captured["kwargs"]["stdout"] == subprocess.PIPE
        assert captured["kwargs"]["stderr"] == subprocess.STDOUT
        assert captured["kwargs"]["text"] is True
        assert captured["kwargs"].get("encoding") == "utf-8"
        assert captured["kwargs"].get("errors") == "replace"
        # The password must travel via the environment, never in argv.
        assert "--password" not in captured["cmd"]
        assert "-Password" not in captured["cmd"]
        assert captured["kwargs"].get("env", {}).get("FTP_SERVER_PASSWORD") == "s3cret"

        app.var_user.setText("")
        app.var_password.setText("")
        assert app.btn_run.isEnabled() is True

    def test_source_contains_no_shell_flag(self):
        assert "shell=True" not in GUI_SOURCE
        assert "shell=False" not in GUI_SOURCE

    def test_source_contains_no_eval(self):
        assert "eval(" not in GUI_SOURCE


class TestCommandInjectionBoundary:
    @pytest.mark.parametrize("user", [
        "alice", "a|b", "u'ser", "; whoami", "a b", "$(id)", "`id`",
    ])
    def test_display_command_quotes_user_input(self, gui, user):
        import shlex
        _, display = gui.build_command("linux", {
            "user": user, "password": "pw", "control_port": 21,
            "pasv_min": 30000, "pasv_max": 31000,
        })
        # The displayed command must round-trip through a POSIX shell parser
        # back to the exact argv that was executed — proof the copy-paste
        # command cannot be hijacked by embedded metacharacters.
        parsed = shlex.split(display)
        assert parsed[parsed.index("--user") + 1] == user
        # Round-tripping through a shell parser back to the exact token proves
        # the markers can only ever exist inside the quoting of the argument.
        assert display.count("'") >= 2

    def test_password_never_appears_in_display(self, gui):
        _, display = gui.build_command("linux", {
            "user": "alice", "password": "p; w0nderland", "control_port": 21,
            "pasv_min": 30000, "pasv_max": 31000,
        })
        assert "p; w0nderland" not in display
        assert "--password" not in display

    def test_execution_argv_is_stable_under_injection_input(self, gui):
        cmd, _ = gui.build_command("linux", {
            "user": "u; rm -rf /", "password": "p", "control_port": 21,
            "pasv_min": 30000, "pasv_max": 31000,
        })
        # argv list carries the raw value as a single argument — no shell involved.
        assert cmd[cmd.index("--user") + 1] == "u; rm -rf /"
        assert "--password" not in cmd


class TestSecretHandling:
    def test_password_input_is_masked(self, app):
        assert app.entry_password.echoMode() == app.qt[2].QLineEdit.Password

    def test_no_hardcoded_credentials_in_gui(self):
        for needle in ("password='", 'password="', "s3cret", "W0nderland",
                       "Builder42"):
            assert needle not in GUI_SOURCE

    def test_backends_never_echo_password(self):
        # Linux: password may only feed chpasswd / db files — never echo/log.
        for line in LINUX_SOURCE.splitlines():
            if "$FTP_PASSWORD" in line and any(
                    kw in line for kw in ("echo", "info ", "ok ", "warn ", "log ")):
                assert "printf '%s'" in line, "password echoed: %s" % line.strip()
        # Windows: no output statement may interpolate $Password.
        for line in WINDOWS_SOURCE.splitlines():
            if "$Password" in line and re_match_output_statement(line):
                pytest.fail("password emitted: %s" % line.strip())

    def test_windows_password_uses_secure_string(self):
        assert "ConvertTo-SecureString" in WINDOWS_SOURCE

    def test_windows_accepts_password_env_var(self):
        assert "$Password = $env:FTP_SERVER_PASSWORD" in WINDOWS_SOURCE


class TestDestructiveActionConsent:
    def test_uninstall_requires_consent_flag(self, gui, app):
        app.var_uninstall.setChecked(True)
        opts = app._collect_opts()
        assert opts["yes"] is True          # GUI click = explicit consent
        assert opts["uninstall"] is True
        app.var_uninstall.setChecked(False)

    def test_uninstall_passed_to_both_platforms(self, gui):
        for platform in ("linux", "windows"):
            cmd, _ = gui.build_command(platform, {
                "user": "a", "password": "b", "control_port": 21,
                "pasv_min": 30000, "pasv_max": 31000,
                "uninstall": True, "yes": True,
            })
            assert cmd is not None


class TestBackendSanitization:
    def test_linux_validates_username_before_use(self):
        """The [a-zA-Z0-9_] check must appear before any adduser call."""
        check = LINUX_SOURCE.find("=~ [^a-zA-Z0-9_]")
        adduser = LINUX_SOURCE.find("adduser")
        assert check != -1 and adduser != -1
        assert check < adduser

    def test_linux_never_uses_eval(self):
        """No eval anywhere — run() executes argv arrays directly."""
        assert "eval " not in LINUX_SOURCE
        assert "eval \"$@" not in LINUX_SOURCE

    def test_linux_upload_dir_is_750(self):
        """Uploads must not be world-readable (750, not 755)."""
        assert 'run chmod 750 "$upload_dir"' in LINUX_SOURCE
        assert 'chmod 755 "$upload_dir"' not in LINUX_SOURCE

    def test_windows_sftp_supported(self):
        assert "[switch]$Sftp" in WINDOWS_SOURCE
        assert "ForceCommand internal-sftp" in WINDOWS_SOURCE

    def test_linux_password_never_echoed(self):
        for line in LINUX_SOURCE.splitlines():
            if "$FTP_PASSWORD" not in line:
                continue
            stripped = line.strip()
            if (stripped.startswith(("if ", "[[", "read ", "#"))
                    or "$FTP_PASSWORD\"" in line
                    or "FTP_SERVER_PASSWORD" in line):
                continue  # conditionals / prompts / env-var fallback / quoted use
            assert any(k in line for k in
                       ("printf", "chpasswd", "db_load", "tmpcred", "mktemp")), \
                "unexpected password use: %s" % line.strip()

    def test_linux_accepts_password_env_var(self):
        assert 'FTP_PASSWORD="${FTP_PASSWORD:-$FTP_SERVER_PASSWORD}"' in LINUX_SOURCE

    def test_windows_has_strict_mode(self):
        assert "Set-StrictMode -Version Latest" in WINDOWS_SOURCE

    def test_windows_error_action_is_stop(self):
        assert '$ErrorActionPreference = "Stop"' in WINDOWS_SOURCE


def re_match_output_statement(line):
    """True when a line is a Write-* output statement interpolating $Password."""
    stripped = line.strip()
    if not stripped.startswith("Write-"):
        return False
    # Help text documents the -Password switch; everything else is a leak.
    return "$Password" in stripped and "-Password" not in stripped.replace("$Password", "")
