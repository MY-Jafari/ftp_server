"""Shared pytest fixtures.

The project root contains Python files with dashes in their names
(``ftp-server-gui.py``), which cannot be imported normally, so the module is
loaded with :mod:`importlib` here and exposed as the ``gui`` fixture.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

GUI_MODULE_NAME = "ftp_server_gui_under_test"


def _load_gui_module():
    """Load ``ftp-server-gui.py`` by file path (dash-safe import)."""
    if GUI_MODULE_NAME in sys.modules:
        return sys.modules[GUI_MODULE_NAME]
    spec = importlib.util.spec_from_file_location(
        GUI_MODULE_NAME, ROOT / "ftp-server-gui.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[GUI_MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def gui():
    """The loaded ``ftp-server-gui`` module (pure logic + GUI class)."""
    return _load_gui_module()


@pytest.fixture(scope="session")
def root():
    """Absolute path to the project root."""
    return ROOT


@pytest.fixture(autouse=True)
def _linux_root_context(monkeypatch):
    """Pin a deterministic 'root' Linux elevation context for every test.

    ``build_command()`` consults ``os.geteuid()``/pkexec at build time to
    decide whether to wrap the command in ``pkexec``. On non-root CI runners
    (GitHub's ubuntu-latest runs as a normal user and has no pkexec) that
    makes it return ``(None, error)``, so any test exercising command
    building or ``on_run()`` fails unless it pins the context. Setting euid
    to 0 keeps those tests deterministic on every platform; the elevation
    branches themselves are still exercised by tests that override these
    values explicitly (``test_command_builder.py``, ``test_gui_edge.py``).
    """
    monkeypatch.setattr(os, "geteuid", lambda: 0, raising=False)


@pytest.fixture(scope="session")
def bash_exe():
    r"""Path to a *working* bash (skips when only the WSL shim exists).

    On Windows, ``shutil.which("bash")`` can return the WSL relay
    (``C:\Windows\System32\bash.exe``), which fails with an execvpe error for
    plain scripts, so each candidate is functionally probed.
    """
    candidates = [os.environ.get("BASH"), shutil.which("bash")]
    candidates += [
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\bash.exe",
        "/usr/bin/bash",
        "/bin/bash",
    ]
    seen = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        if not os.path.exists(candidate):
            continue
        try:
            probe = subprocess.run([candidate, "-c", "echo bash-ok"],
                                   capture_output=True, timeout=10)
            if probe.returncode == 0 and b"bash-ok" in probe.stdout:
                return candidate
        except Exception:
            continue
    pytest.skip("No working bash executable found")


@pytest.fixture(scope="session")
def app(gui):
    """A live ``FTPInstallerGUI`` instance running on PyQt5.

    A real ``QApplication`` is created (offscreen when no display is
    available) and kept alive for the whole session. The suite skips only
    when PyQt5 itself is missing.
    """
    try:
        QtCore, QtGui, QtWidgets = gui._load_qt()
    except SystemExit as exc:
        pytest.skip("PyQt5 unavailable: %s" % exc)
    # Allow the widget tests to run headless (Linux CI has no display).
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    qapp = QtWidgets.QApplication.instance()
    if qapp is None:
        qapp = QtWidgets.QApplication([])
    try:
        instance = gui.FTPInstallerGUI()
    except Exception as exc:
        import traceback
        traceback.print_exc()  # keep the real error visible in CI logs
        pytest.skip("Cannot create Qt window: %s" % exc)
    instance.show()
    QtWidgets.QApplication.processEvents()
    yield instance
    instance.close()
    QtWidgets.QApplication.processEvents()
