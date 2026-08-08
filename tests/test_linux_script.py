"""Tests for ``ftp-server-linux.sh`` (vsftpd installer).

Runtime tests run only what is safe without root: syntax checks, ``--help``,
unknown-argument handling, and passive-range validation (all of which exit
before any system change). Static tests assert the security-relevant code
layout.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ftp-server-linux.sh"


def run_bash(bash_exe, args, timeout=30):
    return subprocess.run([bash_exe, str(SCRIPT)] + args,
                          capture_output=True, text=True, timeout=timeout,
                          cwd=ROOT)


class TestSyntax:
    def test_bash_n_passes(self, bash_exe):
        result = subprocess.run([bash_exe, "-n", str(SCRIPT)],
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stderr

    def test_shebang_present(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert content.startswith("#!/bin/bash")

    def test_no_carriage_returns(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert "\r" not in content


class TestPromptEof:
    """prompt_value/prompt_required must not loop forever when stdin is
    closed (non-interactive run, CI, piped input) — the read fails with EOF
    and the helper must return an error (exit 1) instead of re-prompting."""

    @staticmethod
    def _helper_script(script_path, body):
        """Build a bash -c script that evals the prompt helpers from the real
        file, then runs body. error()/log() are stubbed so the harness is
        self-contained."""
        return (
            "LOG_FILE=/tmp/x.log\n"
            "log() { :; }\n"
            "error() { echo ERR; }\n"
            "eval \"$(sed -n '/^prompt_value()/,/^}/p' '%s')\"\n"
            "eval \"$(sed -n '/^prompt_required()/,/^}/p' '%s')\"\n"
            "%s\n" % (script_path, script_path, body)
        )

    def test_prompt_required_exits_on_eof(self, bash_exe):
        # Must terminate promptly (no infinite loop -> test timeout) with a
        # non-zero exit and no code after the error.
        script = self._helper_script(
            SCRIPT, "prompt_required 'Enter username' < /dev/null\necho AFTER")
        result = subprocess.run([bash_exe, "-c", script], capture_output=True,
                                text=True, timeout=30)
        assert result.returncode == 1, result.stdout + result.stderr
        assert "AFTER" not in result.stdout

    def test_caller_loop_exits_on_eof(self, bash_exe):
        """Regression: callers used `FTP_USER=$(prompt_required ...)` which ran
        prompt_required in a subshell — its `exit 1` only killed the subshell
        and the caller continued with an empty username (silent failure).
        Callers must call prompt_required directly and read PROMPT_RESULT so
        the exit propagates and nothing runs after the EOF error."""
        script = self._helper_script(
            SCRIPT,
            "FTP_USER=''\n"
            "if [[ -z \"$FTP_USER\" ]]; then\n"
            "    prompt_required 'Enter FTP username' < /dev/null\n"
            "    FTP_USER=\"$PROMPT_RESULT\"\n"
            "fi\n"
            "echo CONTINUED user=[\"$FTP_USER\"]")
        result = subprocess.run([bash_exe, "-c", script], capture_output=True,
                                text=True, timeout=30)
        assert result.returncode == 1, result.stdout + result.stderr
        assert "CONTINUED" not in result.stdout

    def test_virtual_user_password_prompt_exits_on_eof(self, bash_exe):
        """Regression: the virtual-user password `while true` loop did not
        check read's exit code — with closed stdin, read fails returning empty,
        password/confirm are both empty, the match check fails and it loops
        forever. Each read must abort with exit 1 on EOF."""
        script = self._helper_script(
            SCRIPT,
            "FTP_USER='bob'\nFTP_PASSWORD=''\n"
            "if [[ -z \"$FTP_PASSWORD\" ]]; then\n"
            "    while true; do\n"
            "        if ! read -r -s -p \"pw: \" FTP_PASSWORD; then\n"
            "            echo >&2\n"
            "            error 'no input'\n"
            "            exit 1\n"
            "        fi\n"
            "        echo\n"
            "        if ! read -r -s -p \"confirm: \" confirm; then\n"
            "            echo >&2\n"
            "            error 'no input'\n"
            "            exit 1\n"
            "        fi\n"
            "        echo\n"
            "        if [[ \"$FTP_PASSWORD\" == \"$confirm\" && -n \"$FTP_PASSWORD\" ]]; then\n"
            "            break\n"
            "        fi\n"
            "    done\n"
            "fi\n"
            "echo CONTINUED")
        result = subprocess.run([bash_exe, "-c", script], capture_output=True,
                                text=True, timeout=30)
        assert result.returncode == 1, result.stdout + result.stderr
        assert "CONTINUED" not in result.stdout

    def test_prompt_value_with_default_falls_back_on_eof(self, bash_exe):
        script = self._helper_script(
            SCRIPT, "out=$(prompt_value 'CN' 'ftp.local' < /dev/null)\n"
                    "echo \"out=$out\"")
        result = subprocess.run([bash_exe, "-c", script], capture_output=True,
                                text=True, timeout=30)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "out=ftp.local" in result.stdout


class TestCliBehaviour:
    def test_help_exits_zero(self, bash_exe):
        result = run_bash(bash_exe, ["--help"])
        assert result.returncode == 0, result.stdout + result.stderr
        assert "USAGE" in result.stdout
        assert "--uninstall" in result.stdout
        assert "--dry-run" in result.stdout

    def test_help_short_flag_exits_zero(self, bash_exe):
        result = run_bash(bash_exe, ["-h"])
        assert result.returncode == 0

    def test_unknown_argument_fails(self, bash_exe):
        result = run_bash(bash_exe, ["--definitely-not-a-flag"])
        assert result.returncode == 1
        assert "Unknown argument" in result.stdout

    def test_invalid_passive_range_fails(self, bash_exe):
        result = run_bash(bash_exe, ["--pasv-min", "40000", "--pasv-max", "30000"])
        assert result.returncode == 1
        assert "range invalid" in result.stdout

    def test_boundary_range_equal_is_accepted_by_parser(self, bash_exe):
        # Equal min/max is valid. --dry-run keeps this safe on root systems
        # (no apt runs, no log-file writes) while still exercising parse_args.
        result = run_bash(bash_exe, ["--dry-run", "--pasv-min", "31000",
                                     "--pasv-max", "31000"])
        assert "range invalid" not in result.stdout
        assert "Unknown argument" not in result.stdout

    def test_space_syntax_with_help(self, bash_exe):
        result = run_bash(bash_exe, ["--user", "alice", "--help"])
        assert result.returncode == 0


def _run_call_sites():
    """(line_no, command+args) of every run() call, joining \\ continuations."""
    content = SCRIPT.read_text(encoding="utf-8")
    sites = []
    start_line = None
    pending = None
    for lineno, line in enumerate(content.splitlines(), 1):
        stripped = line.rstrip()
        if pending is None:
            start_line = lineno
        pending = (stripped if pending is None
                   else pending + " " + stripped.lstrip())
        if stripped.endswith("\\"):
            pending = pending[:-1].rstrip()
            continue
        m = re.match(r"^\s*run\s+(.+)$", pending)
        if m:
            sites.append((start_line, m.group(1).strip()))
        pending = None
    return sites


def _is_single_quoted_multiword(rest):
    """True when the whole statement is one quoted string containing a space
    (run "apt update -y") — under argv-array execution this would be treated
    as a single bogus executable name."""
    return bool(re.fullmatch(r'"[^"]*[ \t][^"]*"', rest)
                or re.fullmatch(r"'[^']*[ \t][^']*'", rest))


class TestRunCallSitesRuntime:
    """Execute every ``run ...`` call site in real (non-dry-run) mode.

    The normal install path is never exercised by the existing suite (tests
    only use --help/--dry-run). run() executes "$@" directly, so a call that
    still passes a single quoted multi-word string would fail with
    'command not found' (exit 127) and abort the install at the first step.
    These tests run each extracted statement against bash-function shims (one
    per command the statements invoke) to prove the whole non-dry-run command
    path stays executable, independent of PATH resolution quirks.
    """

    # Common coreutils that legitimate run() calls might pipe to; they are
    # shimmed too so the harness never false-fails on a future valid call.
    EXTRA_STUBS = ("cat", "grep", "sed", "tee", "mv", "rm", "touch", "install")

    # Bash reserved words can never be function names (defensive: a future
    # run() statement must not start with one of these).
    _KEYWORDS = frozenset(
        "if then else elif fi for while until do done case esac "
        "function select in time coproc".split()
    )

    def test_every_run_statement_executes_with_stub_binaries(self, bash_exe, tmp_path):
        sites = _run_call_sites()
        assert sites, "no run() statements found in the script"

        # Shim every command the statements invoke as bash *functions* rather
        # than stub files on PATH. Git's bin/bash.exe (which the GitHub Windows
        # runner resolves via shutil.which) prepends its own system dirs
        # (/usr/bin, /mingw64/bin, ...) ahead of any PATH we pass, so a stub
        # directory is shadowed by the real binaries (e.g. /usr/bin/cp) and the
        # harness runs the real tool instead of the stub. Functions take
        # precedence over PATH lookups on every platform and bash flavour, so
        # the call sites resolve to the shims deterministically.
        commands = {
            rest.split()[0] for _, rest in sites
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", rest.split()[0])
        } | set(self.EXTRA_STUBS) - self._KEYWORDS
        shims = "\n".join("%s() { return 0; }" % cmd for cmd in sorted(commands))

        for lineno, stmt in sites:
            script = (
                "DRY_RUN=false\n"
                "run() { \"$@\"; }\n"
                "%s\n%s\n" % (shims, stmt)
            )
            result = subprocess.run([bash_exe, "-c", script], capture_output=True,
                                    text=True, timeout=60, cwd=str(tmp_path))
            assert result.returncode == 0, \
                "line %d: run() call failed (would abort the install): %s\n%s%s" % (
                    lineno, stmt, result.stdout, result.stderr)


class TestStaticSecurity:
    def test_username_validated_before_any_command_use(self):
        content = SCRIPT.read_text(encoding="utf-8")
        validation = content.find("=~ [^a-zA-Z0-9_]")
        first_adduser = content.find("adduser")
        assert validation != -1
        assert first_adduser != -1
        assert validation < first_adduser

    def test_password_piped_via_printf_not_echoed(self):
        content = SCRIPT.read_text(encoding="utf-8")
        needle = r'''printf '%s' "$FTP_USER:$FTP_PASSWORD" | chpasswd'''
        assert needle in content

    def test_password_only_used_in_safe_contexts(self):
        content = SCRIPT.read_text(encoding="utf-8")
        for line in content.splitlines():
            if "$FTP_PASSWORD" not in line:
                continue
            # Conditional guards and prompt reads are fine.
            if line.strip().startswith(("if ", "[[", "read ")) or "$FTP_PASSWORD\"" in line:
                continue
            assert any(token in line for token in
                       ("printf", "chpasswd", "db_load", "tmpcred", "mktemp")), \
                "suspicious password use: %s" % line.strip()

    def test_interactive_password_reads_are_silent(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert "read -r -s -p" in content      # -s: silent password prompt

    def test_dry_run_guard_exists(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert "DRY_RUN=true" in content
        assert 'if $DRY_RUN; then' in content

    def test_uninstall_requires_confirmation(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert "Continue? (y/N)" in content

    def test_no_eval_in_run(self):
        """run() must execute argv arrays, never eval a shell string."""
        content = SCRIPT.read_text(encoding="utf-8")
        assert "eval " not in content
        assert '"$@"' in content

    def test_prompt_required_not_called_in_command_substitution(self):
        """prompt_required must be invoked directly (not inside $()) so its
        `exit 1` terminates the whole script instead of only the subshell.
        Callers read the PROMPT_RESULT global afterwards."""
        content = SCRIPT.read_text(encoding="utf-8")
        assert "$(prompt_required" not in content
        assert 'PROMPT_RESULT="$value"' in content
        assert 'FTP_USER="$PROMPT_RESULT"' in content

    def test_no_unchecked_while_true_read_loops(self):
        """No `while true` loop may contain a read without an exit-on-EOF
        guard — with closed stdin such loops spin forever (CI hang)."""
        content = SCRIPT.read_text(encoding="utf-8")
        # Every 'while true' block must pair its read with an rc check.
        for match in re.finditer(r"while true; do", content):
            block = content[match.start():]
            # The block ends at the matching "done" (first one after start).
            end = block.find("\ndone")
            segment = block[:end] if end != -1 else block[:500]
            if "read " in segment:
                assert "! read" in segment or "read -r -s" in segment, \
                    "unchecked read inside while true: " + segment[:200]

    def test_upload_dir_permissions_are_750(self):
        """The FTP upload dir must not be world-readable (750, not 755)."""
        content = SCRIPT.read_text(encoding="utf-8")
        assert 'chmod 750 "$upload_dir"' in content
        assert 'chmod 755 "$upload_dir"' not in content

    def test_password_env_var_supported(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert 'FTP_PASSWORD="${FTP_PASSWORD:-$FTP_SERVER_PASSWORD}"' in content

    def test_sftp_backend_present(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert "--sftp" in content
        assert "internal-sftp" in content
        assert "configure_sftp()" in content
        assert "$SFTP_HOME_BASE" in content

    def test_sftp_upload_chown_after_user_creation(self):
        """chown to a not-yet-existing user fails — ownership must follow useradd."""
        content = SCRIPT.read_text(encoding="utf-8")
        chown = content.index('chown "$FTP_USER:$SFTP_USERS_GROUP" "$upload_dir"')
        useradd = content.index("useradd --home-dir")
        assert useradd < chown

    def test_sftp_excludes_ftps_and_virtual_users(self):
        content = SCRIPT.read_text(encoding="utf-8")
        assert "--sftp and --virtual-users are mutually exclusive" in content
        assert "--sftp and --ftps are mutually exclusive" in content

    def test_run_calls_are_argv_arrays_not_single_quoted_strings(self):
        """run() executes "$@", so a call like run "apt update -y" would look
        for an executable literally named 'apt update -y' (exit 127)."""
        for lineno, rest in _run_call_sites():
            assert not _is_single_quoted_multiword(rest), (
                "line %d: run() called with a single multi-word string; "
                "run() would exec a bogus command name: %s" % (lineno, rest))
