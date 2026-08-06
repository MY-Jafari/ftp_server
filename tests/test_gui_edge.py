"""Edge-path tests for the GUI module (PyQt5).

The main suites already cover the happy paths; these tests target the
branches that are only reached on failure, on other platforms, or through
widget events: font fallbacks, privilege/startup messages, error paths of
``on_run``, stop/copy/close actions, exception paths of the output plumbing,
and ``main()``.

Most tests drive the logic through lightweight stubs so they run on any
platform, including headless CI. A few exercise real PyQt5 widgets and skip
automatically when no Qt window can be created (same contract as test_gui.py).
"""

import os
from types import SimpleNamespace

import pytest


# ---------------------------------------------------------------------------
# Font helpers (pure logic)
# ---------------------------------------------------------------------------

class TestResolveFonts:
    def test_mono_font_picks_first_available_family(self, gui):
        class FakeFonts:
            @staticmethod
            def families():
                return ["Comic Sans", "Cascadia Mono", "Consolas"]
        assert gui.FTPInstallerGUI._resolve_mono_font(FakeFonts) == \
            ("Cascadia Mono", 9)

    def test_mono_font_falls_back_to_courier(self, gui):
        class FakeFonts:
            @staticmethod
            def families():
                return ["Comic Sans"]
        assert gui.FTPInstallerGUI._resolve_mono_font(FakeFonts) == \
            ("Courier New", 9)

    def test_mono_font_survives_families_exception(self, gui):
        class FakeFonts:
            @staticmethod
            def families():
                raise RuntimeError("no fonts")
        assert gui.FTPInstallerGUI._resolve_mono_font(FakeFonts) == \
            ("Courier New", 9)


# ---------------------------------------------------------------------------
# Platform notes & startup messages (pure logic on stubs)
# ---------------------------------------------------------------------------

def make_stub(platform, lines=None):
    return SimpleNamespace(platform=platform, lines=[] if lines is None else lines,
                           append_output=lambda text, tag=None: lines.append((text, tag)))


class TestPlatformNote:
    @pytest.mark.parametrize("platform,expected", [
        ("linux", "vsftpd (Ubuntu/Debian)"),
        ("windows", "IIS FTP Server"),
        ("other", "unsupported platform"),
    ])
    def test_note(self, gui, platform, expected):
        assert gui.FTPInstallerGUI._platform_note(
            SimpleNamespace(platform=platform)) == expected


class TestSetDefaultsMessages:
    """All three privilege branches of _set_defaults, on a logging stub."""

    @pytest.mark.parametrize("geteuid,pkexec_path,expected_text", [
        (0, "/usr/bin/pkexec", "Running as root"),
        (1000, "/usr/bin/pkexec", "elevated via pkexec"),
        (1000, None, "pkexec not found"),
    ])
    def test_linux_branches(self, gui, monkeypatch, geteuid, pkexec_path, expected_text):
        lines = []
        stub = make_stub("linux", lines)
        monkeypatch.setattr(gui.os, "geteuid", lambda: geteuid, raising=False)
        monkeypatch.setattr(gui.shutil, "which",
                            lambda name: pkexec_path if name == "pkexec" else None)
        gui.FTPInstallerGUI._set_defaults(stub)
        texts = [t for t, _ in lines]
        assert any(expected_text in t for t in texts)
        assert any("Fill in the fields" in t for t in texts)

    @pytest.mark.parametrize("admin,expected_text", [
        (True, "Running as Administrator"),
        (False, "UAC prompt"),
    ])
    def test_windows_branches(self, gui, monkeypatch, admin, expected_text):
        lines = []
        stub = make_stub("windows", lines)
        monkeypatch.setattr(gui, "is_admin_windows", lambda: admin)
        gui.FTPInstallerGUI._set_defaults(stub)
        texts = [t for t, _ in lines]
        assert any(expected_text in t for t in texts)

    def test_other_platform(self, gui):
        lines = []
        gui.FTPInstallerGUI._set_defaults(make_stub("other", lines))
        assert [t for t, _ in lines]  # only the banner/backend/fill-in lines


class TestOptionChangeLinuxBranch:
    """The chk_virtual/chk_ipv6 disable branch is Linux-only."""

    class FakeVar:
        def __init__(self, value):
            self.value = value

        def isChecked(self):
            return self.value

        def setChecked(self, value):
            self.value = value

    class FakeWidget:
        def __init__(self):
            self.enabled = True

        def setEnabled(self, value):
            self.enabled = bool(value)

    @pytest.fixture()
    def linux_stub(self):
        return SimpleNamespace(
            platform="linux",
            var_uninstall=self.FakeVar(False),
            var_dry=self.FakeVar(False),
            entry_password=self.FakeWidget(),
            btn_show=self.FakeWidget(),
            chk_virtual=self.FakeWidget(),
            chk_ipv6=self.FakeWidget(),
            chk_sftp=self.FakeWidget(),
        )

    def test_linux_toggles_disabled_in_non_normal_mode(self, gui, linux_stub):
        """Virtual users & IPv6 are Linux-only and disable in dry/uninstall;
        SFTP works on both platforms so it stays enabled."""
        linux_stub.var_dry.setChecked(True)
        gui.FTPInstallerGUI.on_option_change(linux_stub)
        for w in (linux_stub.entry_password, linux_stub.btn_show,
                  linux_stub.chk_virtual, linux_stub.chk_ipv6):
            assert w.enabled is False
        assert linux_stub.chk_sftp.enabled is True

    def test_linux_toggles_normal_again(self, gui, linux_stub):
        gui.FTPInstallerGUI.on_option_change(linux_stub)
        for w in (linux_stub.entry_password, linux_stub.btn_show,
                  linux_stub.chk_virtual, linux_stub.chk_ipv6,
                  linux_stub.chk_sftp):
            assert w.enabled is True


# ---------------------------------------------------------------------------
# Style setup (real Qt widgets, skipped headless)
# ---------------------------------------------------------------------------

class TestSetupStyle:
    def test_stylesheet_is_applied(self, app):
        assert "QPushButton#btnRun" in app.styleSheet()
        assert "QTextEdit#console" in app.styleSheet()

    def test_reapply_is_idempotent(self, app):
        app._setup_style()
        assert "QPushButton#btnRun" in app.styleSheet()


# ---------------------------------------------------------------------------
# on_run failure paths (real Qt widgets, skipped headless)
# ---------------------------------------------------------------------------

class TestOnRunErrorPaths:
    def test_already_running_is_rejected(self, app):
        app.proc = object()
        try:
            app.var_user.setText("alice")
            app.var_password.setText("pw")
            app.on_run()
            last = app.txt.toPlainText().splitlines()[-1]
            assert "already running" in last
        finally:
            app.proc = None
            app.var_user.setText("")
            app.var_password.setText("")

    def test_validation_error_blocks_run(self, app):
        app.var_user.setText("")
        app.var_password.setText("")
        app.var_dry.setChecked(False)
        app.var_uninstall.setChecked(False)
        app.on_run()
        last = app.txt.toPlainText().splitlines()[-1]
        assert "ERROR" in last
        assert app.lbl_status.text() == "Check the form"

    def test_missing_backend_blocks_run(self, gui, app, monkeypatch):
        monkeypatch.setattr(gui, "LINUX_SCRIPT", "/nonexistent/linux.sh")
        monkeypatch.setattr(gui, "WINDOWS_SCRIPT", "/nonexistent/windows.ps1")
        app.var_user.setText("alice")
        app.var_password.setText("pw")
        app.var_dry.setChecked(False)
        app.var_uninstall.setChecked(False)
        app.on_run()
        try:
            last = app.txt.toPlainText().splitlines()[-1]
            assert "ERROR" in last
            assert app.lbl_status.text() == "Cannot run"
        finally:
            app.var_user.setText("")
            app.var_password.setText("")

    def test_popen_failure_is_handled(self, gui, app, monkeypatch):
        def boom(*args, **kwargs):
            raise OSError("cannot spawn")
        monkeypatch.setattr(gui.subprocess, "Popen", boom)
        monkeypatch.setattr(gui, "is_admin_windows", lambda: True)
        monkeypatch.setattr(app, "_ui", lambda fn: fn())  # run synchronously
        app.var_user.setText("alice")
        app.var_password.setText("pw")
        app.var_dry.setChecked(False)
        app.var_uninstall.setChecked(False)
        try:
            app.on_run()
            last = app.txt.toPlainText().splitlines()[-1]
            assert "could not start process" in last
            assert app.btn_run.isEnabled() is True
            assert app.lbl_status.text() == "Done"
        finally:
            app.var_user.setText("")
            app.var_password.setText("")

    def test_windows_uac_elevation_path(self, gui, app, monkeypatch):
        if app.platform != "windows":
            pytest.skip("Windows-only behaviour")
        captured = {}

        def fake_elevate(cmd):
            captured["cmd"] = cmd
            # The env is set only for the spawn — the child inherits it then.
            captured["env_at_spawn"] = os.environ.get("FTP_SERVER_PASSWORD")

        monkeypatch.setattr(gui, "is_admin_windows", lambda: False)
        monkeypatch.setattr(gui, "elevate_windows", fake_elevate)
        app.var_user.setText("alice")
        app.var_password.setText("pw")
        try:
            app.on_run()
            assert captured["cmd"] is not None
            assert "--password" not in captured["cmd"]
            assert "-Password" not in captured["cmd"]
            assert captured["env_at_spawn"] == "pw"
            # The secret must not linger for later, password-less runs.
            assert os.environ.get("FTP_SERVER_PASSWORD") is None
            assert app.lbl_status.text() == "Elevated launch requested"
            assert app.btn_run.isEnabled() is True
        finally:
            app.var_user.setText("")
            app.var_password.setText("")
            os.environ.pop("FTP_SERVER_PASSWORD", None)


class TestUiSignalConnection:
    """The class-level queued signal is connected in __init__ and callables
    are delivered through _on_ui_callable (exceptions swallowed)."""

    def test_signal_connected_on_real_window(self, app):
        # With a real PyQt5 window the signal must be connected (not None)
        # and emitting a callable must run it on the GUI thread.
        assert app._ui_signal is not None
        ran = []
        app._ui(lambda: ran.append(1))
        from PyQt5 import QtWidgets
        for _ in range(50):
            QtWidgets.QApplication.processEvents()
        assert ran == [1]

    def test_class_signal_is_queued_connection(self, gui):
        """The bridge must be a queued signal (thread-safe) — static check
        that _ui_signal is a pyqtSignal instance on the class.

        Uses only the ``gui`` fixture (unlike the ``app``-based tests, which
        skip automatically), so the PyQt5 import is guarded explicitly:
        on CI runners where the pip wheel is installed but the Qt C++
        libraries are missing (e.g. a bare ubuntu-latest image without
        libGL/libEGL), this must skip rather than fail.
        """
        QtCore = pytest.importorskip("PyQt5.QtCore")
        sig = gui.FTPInstallerGUI._ui_signal
        assert isinstance(sig, QtCore.pyqtSignal)

    def test_on_ui_callable_swallows_exceptions(self, gui):
        called = []

        def boom():
            called.append("boom")
            raise RuntimeError("callback error")

        stub = SimpleNamespace()
        gui.FTPInstallerGUI._on_ui_callable(stub, boom)  # must not raise
        assert called == ["boom"]



class TestThreadToUiBridge:
    """Regression: worker-thread output must reach the GUI via the queued
    signal (the old QMetaObject.invokeMethod-with-callable call silently
    raised TypeError on PyQt5, so the console stayed empty and the Run/Stop
    buttons never returned to their idle state)."""

    def test_real_event_loop_delivers_worker_output(self, app):
        import threading
        from PyQt5 import QtCore

        received = []
        # Drive the real queued signal: emit from a worker thread, let the
        # event loop deliver it to _on_ui_callable on the GUI thread.
        def worker():
            app._ui(lambda: received.append("from-worker"))
            app._ui(lambda: app.append_output("worker-line", "ok"))

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        thread.join(timeout=5)

        # Pump the event loop until the queued deliveries land.
        from PyQt5 import QtWidgets
        deadline = 0
        while not received and deadline < 200:
            QtWidgets.QApplication.processEvents()
            QtCore.QThread.msleep(10)
            deadline += 1
        assert received == ["from-worker"]
        assert "worker-line" in app.txt.toPlainText()

    def test_finish_reenables_buttons_through_signal(self, app):
        """_finish() must restore Run/Stop via the real queued signal."""
        from PyQt5 import QtCore, QtWidgets
        app.btn_run.setEnabled(False)
        app.btn_stop.setEnabled(True)
        app.set_status("Running...")

        app._finish()
        deadline = 0
        while app.btn_run.isEnabled() is False and deadline < 200:
            QtWidgets.QApplication.processEvents()
            QtCore.QThread.msleep(10)
            deadline += 1
        assert app.btn_run.isEnabled() is True
        assert app.btn_stop.isEnabled() is False
        assert app.lbl_status.text() == "Done"


class TestRunProcessStopAndFailure:
    class FakeProc:
        def __init__(self, lines, code=0, raise_on_iter=False):
            self._lines = lines
            self._raise = raise_on_iter
            self.returncode = code
            self.terminated = False
            self.waited = False

        @property
        def stdout(self):
            if self._raise:
                raise RuntimeError("read failure")
            return iter(self._lines)

        def terminate(self):
            self.terminated = True

        def wait(self):
            self.waited = True
            return self.returncode

    def test_stop_requested_terminates_and_breaks(self, app, monkeypatch):
        monkeypatch.setattr(app, "_ui", lambda fn: fn())
        app.stop_requested = True
        proc = self.FakeProc(["line1", "line2"])
        try:
            app._run_process(proc)
            assert proc.terminated is True
            assert proc.waited is True
            assert app.proc is None
            assert any("finished (exit code 0)" in t
                       for t in app.txt.toPlainText().splitlines())
        finally:
            app.proc = None
            app.stop_requested = False

    def test_normal_streaming_appends_each_line(self, app, monkeypatch):
        monkeypatch.setattr(app, "_ui", lambda fn: fn())
        app.stop_requested = False
        proc = self.FakeProc(["line A", "line B"])
        try:
            app._run_process(proc)
            lines = app.txt.toPlainText().splitlines()
            assert "line A" in lines and "line B" in lines
            assert any("finished (exit code 0)" in t for t in lines)
            assert app.proc is None
        finally:
            app.proc = None

    def test_exception_during_read_is_swallowed(self, app, monkeypatch):
        monkeypatch.setattr(app, "_ui", lambda fn: fn())
        proc = self.FakeProc([], code=3, raise_on_iter=True)
        try:
            app._run_process(proc)
            assert proc.waited is True
            assert any("finished (exit code 3)" in t
                       for t in app.txt.toPlainText().splitlines())
        finally:
            app.proc = None


class TestOnStop:
    def test_requests_stop(self, app):
        app.stop_requested = False
        app.on_stop()
        assert app.stop_requested is True
        last = app.txt.toPlainText().splitlines()[-1]
        assert "Stop requested" in last

    def test_terminates_running_process(self, app):
        terminated = []

        class FakeProc:
            def terminate(self):
                terminated.append(True)

        app.proc = FakeProc()
        try:
            app.on_stop()
            assert terminated == [True]
        finally:
            app.proc = None

    def test_terminate_exception_is_swallowed(self, app):
        class BrokenProc:
            def terminate(self):
                raise OSError("cannot kill")

        app.proc = BrokenProc()
        try:
            app.on_stop()  # must not raise
            assert app.stop_requested is True
        finally:
            app.proc = None


class TestOnRunNoPasswordDryRun:
    def test_dry_run_without_password_reaches_popen(self, gui, app, monkeypatch):
        """Dry-run allows empty credentials; the env must stay None."""
        captured = {}

        class FakeProc:
            returncode = 0
            stdout = iter([])

            def wait(self):
                return 0

            def terminate(self):
                pass

        class SyncThread:
            def __init__(self, target, args=(), daemon=None):
                self.target, self.args = target, args

            def start(self):
                self.target(*self.args)

        def fake_popen(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["kwargs"] = kwargs
            return FakeProc()

        monkeypatch.setattr(gui.subprocess, "Popen", fake_popen)
        monkeypatch.setattr(gui, "is_admin_windows", lambda: True)
        monkeypatch.setattr(gui.threading, "Thread", SyncThread)
        monkeypatch.setattr(app, "_ui", lambda fn: fn())
        app.var_user.setText("alice")
        app.var_password.setText("")
        app.var_dry.setChecked(True)
        app.var_uninstall.setChecked(False)
        try:
            app.on_run()
            assert "--dry-run" in captured["cmd"] or "-DryRun" in captured["cmd"]
            assert captured["kwargs"].get("env") is None
        finally:
            app.var_user.setText("")
            app.var_dry.setChecked(False)

    def test_windows_uac_elevation_without_password(self, gui, app, monkeypatch):
        if app.platform != "windows":
            pytest.skip("Windows-only behaviour")
        elevated = []
        monkeypatch.setattr(gui, "is_admin_windows", lambda: False)
        monkeypatch.setattr(gui, "elevate_windows", lambda cmd: elevated.append(cmd))
        app.var_user.setText("alice")
        app.var_password.setText("")
        app.var_dry.setChecked(True)  # dry-run: credentials are optional
        try:
            app.on_run()
            assert elevated
            assert os.environ.get("FTP_SERVER_PASSWORD") is None
            assert app.lbl_status.text() == "Elevated launch requested"
        finally:
            app.var_user.setText("")
            app.var_dry.setChecked(False)


class TestOnCopy:
    def test_copies_display_command(self, app):
        QtWidgets = app.qt[2]
        app.var_user.setText("alice")
        app.var_password.setText("pw")
        try:
            app.on_copy()
            assert app.lbl_status.text() == "Copied"
            copied = QtWidgets.QApplication.clipboard().text()
            assert "--user alice" in copied or "-User alice" in copied
        finally:
            app.var_user.setText("")
            app.var_password.setText("")

    def test_copy_without_password(self, app):
        QtWidgets = app.qt[2]
        app.var_user.setText("alice")
        app.var_password.setText("")
        try:
            app.on_copy()
            assert app.lbl_status.text() == "Copied"
            copied = QtWidgets.QApplication.clipboard().text()
            assert "--user alice" in copied or "-User alice" in copied
        finally:
            app.var_user.setText("")

    def test_copy_with_missing_backend_copies_nothing(self, gui, app, monkeypatch):
        """A failed build_command (missing backend) must not touch the clipboard."""
        monkeypatch.setattr(gui, "LINUX_SCRIPT", "/nonexistent/l.sh")
        monkeypatch.setattr(gui, "WINDOWS_SCRIPT", "/nonexistent/w.ps1")
        QtWidgets = app.qt[2]
        QtWidgets.QApplication.clipboard().setText("sentinel")
        app.set_status("Ready")
        app.var_user.setText("alice")
        app.var_password.setText("pw")
        try:
            app.on_copy()
            assert QtWidgets.QApplication.clipboard().text() == "sentinel"
            assert app.lbl_status.text() == "Ready"
        finally:
            app.var_user.setText("")
            app.var_password.setText("")


# ---------------------------------------------------------------------------
# Close / output plumbing exceptions (pure logic on stubs)
# ---------------------------------------------------------------------------

class TestOnClose:
    def _stub(self, gui, proc=None):
        stub = SimpleNamespace(stop_requested=False, proc=proc, closed=False)
        stub._shutdown = gui.FTPInstallerGUI._shutdown.__get__(stub)
        stub.close = lambda: setattr(stub, "closed", True)
        return stub

    def test_terminates_running_process(self, gui):
        proc = SimpleNamespace(terminated=False)
        proc.terminate = lambda: setattr(proc, "terminated", True)
        stub = self._stub(gui, proc)
        gui.FTPInstallerGUI.on_close(stub)
        assert stub.stop_requested is True
        assert proc.terminated is True
        assert stub.closed is True

    def test_terminate_exception_swallowed(self, gui):
        proc = SimpleNamespace()
        proc.terminate = lambda: (_ for _ in ()).throw(RuntimeError("gone"))
        stub = self._stub(gui, proc)
        gui.FTPInstallerGUI.on_close(stub)  # must not raise
        assert stub.closed is True

    def test_no_process_just_closes(self, gui):
        stub = self._stub(gui, None)
        gui.FTPInstallerGUI.on_close(stub)
        assert stub.closed is True

    def test_shutdown_terminates_running_process(self, app):
        proc = SimpleNamespace(terminated=False)
        proc.terminate = lambda: setattr(proc, "terminated", True)
        app.proc = proc
        try:
            app._shutdown()
            assert app.stop_requested is True
            assert proc.terminated is True
        finally:
            app.proc = None
            app.stop_requested = False


class TestUiException:
    def test_ui_falls_back_inline_when_no_signal(self, gui):
        """Without a real Qt signal (pure-logic stub), _ui runs inline."""
        called = []
        stub = SimpleNamespace(_ui_signal=None)
        gui.FTPInstallerGUI._ui(stub, lambda: called.append(1))  # must not raise
        assert called == [1]

    def test_ui_swallows_inline_callable_exception(self, gui):
        stub = SimpleNamespace(_ui_signal=None)
        gui.FTPInstallerGUI._ui(stub, lambda: (_ for _ in ()).throw(RuntimeError("boom")))

    def test_ui_signal_emit_is_used_when_present(self, gui):
        received = []

        class FakeSignal:
            def emit(self, fn):
                received.append("emitted")
                fn()

        stub = SimpleNamespace(_ui_signal=FakeSignal())
        gui.FTPInstallerGUI._ui(stub, lambda: received.append("ran"))
        assert received == ["emitted", "ran"]

    def test_ui_emit_after_window_close_is_swallowed(self, gui):
        """Emit must never raise from a worker thread even when the C++
        window object is gone (closed mid-run)."""
        class DeletedSignal:
            def emit(self, fn):
                raise RuntimeError("wrapped C/C++ object of type "
                                   "FTPInstallerGUI has been deleted")

        stub = SimpleNamespace(_ui_signal=DeletedSignal())
        gui.FTPInstallerGUI._ui(stub, lambda: None)  # must not raise


class TestSetStatusException:
    def test_dot_failure_swallowed(self, gui):
        class Dot:
            def setStyleSheet(self, *a, **k):
                raise RuntimeError("no dot")

        stub = SimpleNamespace(lbl_status=SimpleNamespace(setText=lambda *a, **k: None),
                               _dot=Dot())
        gui.FTPInstallerGUI.set_status(stub, "done")
        # The color is tracked even when the widget call fails.
        assert stub._dot_color == gui.GREEN_TEXT


class TestAppendOutputEmpty:
    def test_empty_text_is_ignored(self, gui):
        # Returns before touching any widget attribute.
        gui.FTPInstallerGUI.append_output(object(), "")


class TestMainFallbacks:
    def _main_with_fake_qt(self, gui, monkeypatch, fake_qt, called):
        class FakeGUI:
            def __init__(self):
                called["gui"] = True

            def show(self):
                called["show"] = True

        monkeypatch.setattr(gui, "_load_qt", lambda: fake_qt)
        monkeypatch.setattr(gui, "FTPInstallerGUI", FakeGUI)
        assert gui.main() == 0
        for key in ("created", "quit", "gui", "show"):
            assert called.get(key) is True, key

    def test_main_without_hidpi_attr(self, gui, monkeypatch):
        """A Qt without AA_EnableHighDpiScaling: the guard branch is skipped."""
        called = {}

        class FakeQApp:
            def __init__(self, argv=None):
                called["created"] = True

            @classmethod
            def instance(cls):
                return None

            @staticmethod
            def setAttribute(*a, **k):
                called["attr"] = True

            def setStyle(self, *a, **k):
                called["style"] = True

            def setQuitOnLastWindowClosed(self, *a, **k):
                called["quit"] = True

            def exec_(self):
                return 0

        class FakeQtWidgets:
            QApplication = FakeQApp
            QStyleFactory = type("FS", (), {"create": staticmethod(lambda n: n)})

        fake_qt = (SimpleNamespace(Qt=SimpleNamespace()), None, FakeQtWidgets)
        self._main_with_fake_qt(gui, monkeypatch, fake_qt, called)
        assert "attr" not in called  # guard branch skipped

    def test_main_handles_style_and_hidpi_failures(self, gui, monkeypatch):
        """setAttribute/setStyle raising must not abort startup."""
        called = {}

        class FakeQApp:
            def __init__(self, argv=None):
                called["created"] = True

            @classmethod
            def instance(cls):
                return None

            @staticmethod
            def setAttribute(*a, **k):
                raise RuntimeError("no hidpi")

            def setStyle(self, *a, **k):
                raise RuntimeError("no fusion")

            def setQuitOnLastWindowClosed(self, *a, **k):
                called["quit"] = True

            def exec_(self):
                return 0

        class FakeQtWidgets:
            QApplication = FakeQApp

            class QStyleFactory:
                @staticmethod
                def create(name):
                    raise RuntimeError("no style")

        # AA_EnableHighDpiScaling present, but setAttribute/setStyle raise.
        fake_qt = (SimpleNamespace(Qt=SimpleNamespace(AA_EnableHighDpiScaling=1)),
                   None, FakeQtWidgets)
        self._main_with_fake_qt(gui, monkeypatch, fake_qt, called)


class TestMain:
    def test_main_creates_app_and_runs_loop(self, gui, monkeypatch):
        called = {}

        class FakeQApp:
            def __init__(self, argv=None):
                called["created"] = True

            @classmethod
            def instance(cls):
                return None

            @staticmethod
            def setAttribute(*a, **k):
                called["attr"] = True

            def setStyle(self, *a, **k):
                called["style"] = True

            def setQuitOnLastWindowClosed(self, *a, **k):
                called["quit"] = True

            def exec_(self):
                return 0

        class FakeStyleFactory:
            @staticmethod
            def create(name):
                return name

        class FakeQtWidgets:
            QApplication = FakeQApp
            QStyleFactory = FakeStyleFactory

        fake_qt = (SimpleNamespace(Qt=SimpleNamespace(AA_EnableHighDpiScaling=1)),
                   None, FakeQtWidgets)

        class FakeGUI:
            def __init__(self):
                called["gui"] = True

            def show(self):
                called["show"] = True

        monkeypatch.setattr(gui, "_load_qt", lambda: fake_qt)
        monkeypatch.setattr(gui, "FTPInstallerGUI", FakeGUI)
        assert gui.main() == 0
        for key in ("attr", "created", "style", "quit", "gui", "show"):
            assert called.get(key) is True, key
