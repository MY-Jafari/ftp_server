#!/usr/bin/env python3
"""
ftp-server-gui.py — Cross-platform graphical launcher for the FTP Server Auto Installer.

  Linux   -> ftp-server-linux.sh    (vsftpd)
  Windows -> ftp-server-windows.ps1 (IIS FTP)

The GUI builds the correct command line for the detected platform, runs the
installer, and streams its output into the window with color-coded lines.

Requirements: Python 3.8+ with PyQt5.
  pip install PyQt5
  (Debian/Ubuntu alternative:  sudo apt install python3-pyqt5)

Usage:
  python3 ftp-server-gui.py        # or:  ./ftp-server --gui

Privileges:
  - Linux: elevated via pkexec when not run as root (GUI password prompt).
  - Windows: re-launches elevated via UAC when not already Administrator.

Headless CI: set QT_QPA_PLATFORM=offscreen so the widget tests run without
a display (the test suite does this automatically).
"""

import os
import re
import shutil
import subprocess
import sys
import threading

APP_NAME = "FTP Server Auto Installer"
VERSION = "2.1"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LINUX_SCRIPT = os.path.join(SCRIPT_DIR, "ftp-server-linux.sh")
WINDOWS_SCRIPT = os.path.join(SCRIPT_DIR, "ftp-server-windows.ps1")

# ---------------------------------------------------------------------------
#   Design tokens — GitHub-dark inspired design system
#   (colors, type, spacing are centralized here so the UI stays consistent)
# ---------------------------------------------------------------------------

BG_APP = "#0d1117"          # window canvas
BG_SURFACE = "#161b22"      # header / status bar / console header
BG_ELEVATED = "#1c2128"     # buttons, chips, console panel
BG_INPUT = "#0d1117"        # entry / spinbox field background
BG_HOVER = "#21262d"        # button hover
BG_PRESSED = "#0e1116"      # button pressed
BORDER = "#2d333b"          # hairlines / borders
BORDER_SOFT = "#21262d"     # disabled borders
TEXT_PRIMARY = "#e6edf3"
TEXT_SECONDARY = "#8b949e"
TEXT_MUTED = "#6e7681"
ACCENT = "#2f81f7"
GREEN = "#238636"           # Run button
GREEN_HOVER = "#2ea043"
GREEN_TEXT = "#3fb950"
RED = "#da3633"             # Stop button
RED_HOVER = "#f85149"
RED_TEXT = "#f85149"
AMBER = "#d29922"
PURPLE = "#a371f7"

CONSOLE_BG = "#0a0c10"

STATUS_COLORS = {
    "ready": TEXT_SECONDARY,
    "running...": ACCENT,
    "done": GREEN_TEXT,
    "copied": GREEN_TEXT,
    "check the form": AMBER,
    "cannot run": RED_TEXT,
    "elevated launch requested": AMBER,
}

# Spacing scale (px)
PAD_PAGE = 20
PAD_ROW = 8

# ---------------------------------------------------------------------------
#   Platform detection & command building (pure logic, unit-testable)
# ---------------------------------------------------------------------------

def detect_platform():
    """Return 'linux', 'windows' or 'other'."""
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform.startswith("win"):
        return "windows"
    return "other"


def build_command(platform, opts):
    """Build the argv list for the given platform and options dict.

    opts keys: user, password, ftps, sftp, virtual_users, ipv6, control_port,
               pasv_min, pasv_max, dry_run, uninstall, yes
    Returns: (argv_list, display_string) or (None, error_message).
    """
    dry_run = bool(opts.get("dry_run"))

    if platform == "linux":
        if not os.path.isfile(LINUX_SCRIPT):
            return None, "Not found: %s" % LINUX_SCRIPT
        args = []
        if opts.get("user"):
            args += ["--user", opts["user"]]
        # The password is intentionally NOT placed on the command line — it
        # would be visible in ps/proc/<pid>/cmdline and shell history. The GUI
        # delivers it through the FTP_SERVER_PASSWORD environment variable.
        if opts.get("ftps"):
            args += ["--ftps"]
        if opts.get("sftp"):
            args += ["--sftp"]
        if opts.get("virtual_users"):
            args += ["--virtual-users"]
        if opts.get("ipv6"):
            args += ["--ipv6"]
        args += ["--control-port", str(opts.get("control_port", 21)),
                 "--pasv-min", str(opts.get("pasv_min", 30000)),
                 "--pasv-max", str(opts.get("pasv_max", 31000))]
        if dry_run:
            args += ["--dry-run"]
        if opts.get("uninstall"):
            args += ["--uninstall"]
        if opts.get("yes"):
            args += ["--yes"]

        cmd = ["bash", LINUX_SCRIPT] + args
        if not dry_run and not opts.get("uninstall") and hasattr(os, "geteuid") and os.geteuid() != 0:
            if shutil.which("pkexec"):
                cmd = ["pkexec", "bash", LINUX_SCRIPT] + args
            else:
                return None, ("This script needs root privileges.\n"
                              "Run this GUI with:  sudo python3 ftp-server-gui.py\n"
                              "(pkexec was not found on this system.)")
        if opts.get("uninstall") and hasattr(os, "geteuid") and os.geteuid() != 0:
            # Uninstall is destructive: never auto-elevate silently, require root GUI.
            return None, ("Uninstall needs root privileges.\n"
                          "Run this GUI with:  sudo python3 ftp-server-gui.py")
        return cmd, display_command(cmd, LINUX_SCRIPT)

    if platform == "windows":
        if not os.path.isfile(WINDOWS_SCRIPT):
            return None, "Not found: %s" % WINDOWS_SCRIPT
        args = []
        if opts.get("user"):
            args += ["-User", opts["user"]]
        # Password is passed via FTP_SERVER_PASSWORD env var, never in argv.
        if opts.get("ftps"):
            args += ["-EnableFTPS"]
        if opts.get("sftp"):
            args += ["-Sftp"]
        args += ["-ControlPort", str(opts.get("control_port", 21)),
                 "-PasvMinPort", str(opts.get("pasv_min", 30000)),
                 "-PasvMaxPort", str(opts.get("pasv_max", 31000))]
        if dry_run:
            args += ["-DryRun"]
        if opts.get("uninstall"):
            args += ["-Uninstall"]
        if opts.get("yes"):
            args += ["-Yes"]

        cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
               "-File", WINDOWS_SCRIPT] + args
        return cmd, display_command(cmd, WINDOWS_SCRIPT)

    return None, "Unsupported platform: %s" % platform


def shlex_quote(s):
    """Minimal shell quoting for the displayed command (best-effort)."""
    if re.match(r"^[A-Za-z0-9_./:=@%+-]+$", s):
        return s
    return "'" + s.replace("'", "'\\''") + "'"


def display_command(cmd, script_path):
    """Join an argv list into the display string.

    The backend script path is ALWAYS single-quoted, regardless of whether
    its current value happens to look "safe": the project directory may live
    under a path containing spaces or other shell metacharacters (e.g. a
    clone into "My Projects/ftp-server"), and a copy-paste of an unquoted
    path would then break or, worse, be interpreted by the shell.
    """
    return " ".join(
        shlex_quote(c) if c != script_path else
        "'" + c.replace("'", "'\\''") + "'"
        for c in cmd
    )


def is_admin_windows():
    """Return True when running with Administrator rights on Windows."""
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return True


def elevate_windows(cmd_args):
    """Re-launch the PowerShell command elevated (UAC) in its own console."""
    import ctypes
    quoted = " ".join('"%s"' % a.replace('"', '\\"') for a in cmd_args)
    ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell.exe",
                                        quoted, None, 1)


# ---------------------------------------------------------------------------
#   GUI
# ---------------------------------------------------------------------------

try:
    from PyQt5 import QtCore, QtGui, QtWidgets
    _QT_AVAILABLE = True
except Exception:  # pragma: no cover — module must stay importable without PyQt5
    QtCore = QtGui = QtWidgets = None
    _QT_AVAILABLE = False


def _asset_url(name):
    """Absolute file:// URL for a tiny QSS image asset (checkmark, arrows)."""
    return os.path.join(SCRIPT_DIR, "assets", name).replace("\\", "/")


class FTPInstallerGUI(QtWidgets.QWidget if QtWidgets else object):
    """Main application window (PyQt5)."""

    # Thread-safe bridge: worker threads emit this queued signal instead of
    # touching widgets directly. PyQt5's QMetaObject.invokeMethod cannot take
    # a plain Python callable (TypeError), so we connect a real signal and
    # emit it from the worker thread (queued connection -> runs in the GUI
    # thread, safe from any thread).
    _ui_signal = QtCore.pyqtSignal(object) if QtCore is not None else None

    TAG_STYLE = {
        "out":     ("#c9d1d9", "normal"),
        "info":    ("#58a6ff", "normal"),
        "ok":      ("#3fb950", "normal"),
        "warn":    ("#d29922", "normal"),
        "err":     ("#f85149", "normal"),
        "dry":     ("#a371f7", "normal"),
        "note":    ("#79c0ff", "italic"),
        "banner":  ("#f0f6fc", "bold"),
    }

    def __init__(self, qt=None):
        self.qt = qt if qt is not None else _load_qt()
        QtCore, QtGui, QtWidgets = self.qt
        self.platform = detect_platform()
        self.proc = None
        self.stop_requested = False
        super().__init__()
        self.setWindowTitle("%s v%s  —  %s" % (APP_NAME, VERSION, self.platform.title()))
        self.resize(960, 800)
        self.setMinimumSize(800, 560)

        self.ui_font = QtWidgets.QApplication.font()
        self.mono_font = self._resolve_mono_font(QtGui.QFontDatabase)

        self._setup_style()
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        splitter.setHandleWidth(10)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_form())
        splitter.addWidget(self._build_output())
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([360, 580])

        wrapper = QtWidgets.QWidget()
        wlay = QtWidgets.QVBoxLayout(wrapper)
        wlay.setContentsMargins(PAD_PAGE, 12, PAD_PAGE, 12)
        wlay.addWidget(splitter, 1)
        root.addWidget(wrapper, 1)
        root.addWidget(self._build_statusbar())

        if self._ui_signal is not None:  # pragma: no branch — None only w/o PyQt5
            self._ui_signal.connect(self._on_ui_callable)

        self._set_defaults()

    # ---- design-system helpers --------------------------------------------

    def _on_ui_callable(self, fn):
        """Run a queued UI callable (connected to ``_ui_signal``)."""
        try:
            fn()
        except Exception:
            pass

    @staticmethod
    def _resolve_mono_font(fontdb):
        """Pick the best available monospace family for the console."""
        try:
            families = {f.lower(): f for f in fontdb.families()}
        except Exception:
            families = {}
        for candidate in ("Cascadia Mono", "Consolas", "Menlo",
                          "DejaVu Sans Mono", "Liberation Mono", "Courier New"):
            if candidate.lower() in families:
                return (families[candidate.lower()], 9)
        return ("Courier New", 9)

    def _section_label(self, layout, text):
        """Small uppercase section heading (GitHub-style settings)."""
        QtWidgets = self.qt[2]
        lbl = QtWidgets.QLabel(text.upper())
        lbl.setObjectName("sectionLabel")
        layout.addWidget(lbl)
        layout.addSpacing(4)

    def _field_label(self, layout, text):
        QtWidgets = self.qt[2]
        lbl = QtWidgets.QLabel(text)
        lbl.setObjectName("fieldLabel")
        layout.addWidget(lbl)
        layout.addSpacing(4)

    def _chip(self, layout, text, accent=False):
        """Small bordered status chip (QSS-styled)."""
        QtWidgets = self.qt[2]
        lbl = QtWidgets.QLabel(text)
        lbl.setObjectName("chip")
        if accent:
            lbl.setProperty("accent", True)
        layout.addWidget(lbl)
        return lbl

    def _hairline(self, layout):
        QtWidgets = self.qt[2]
        line = QtWidgets.QFrame()
        line.setObjectName("hairline")
        line.setFixedHeight(1)
        layout.addWidget(line)
        layout.addSpacing(10)

    def _build_logo(self, layout):
        """App logo: accent rounded square with a server-rack glyph."""
        QtCore, QtGui, QtWidgets = self.qt
        pixmap = QtGui.QPixmap(34, 34)
        pixmap.fill(QtCore.Qt.transparent)
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QColor(ACCENT))
        painter.drawRoundedRect(0, 0, 33, 33, 9, 9)
        painter.setBrush(QtGui.QColor("#ffffff"))
        for y in (10, 15, 20):
            painter.drawRoundedRect(9, y, 16, 2, 1, 1)
        painter.end()
        lbl = QtWidgets.QLabel()
        lbl.setPixmap(pixmap)
        layout.addWidget(lbl)
        return lbl

    # ---- Qt theme (QSS) ---------------------------------------------------

    def _setup_style(self):
        qss = """
QWidget {
    background-color: %(bg_app)s;
    color: %(text_primary)s;
    font-size: 13px;
}
QLabel { background: transparent; }
QLabel#appTitle { font-size: 15px; font-weight: 700; }
QLabel#appSub { color: %(text_secondary)s; font-size: 12px; }
QLabel#consoleTitle { font-size: 12px; font-weight: 700; }
QLabel#sectionLabel { color: %(text_secondary)s; font-size: 10px; font-weight: 700; }
QLabel#fieldLabel { color: %(text_secondary)s; font-size: 12px; }
QLabel#muted { color: %(text_muted)s; font-size: 11px; }
QLabel#chip {
    background-color: %(bg_elevated)s; border: 1px solid %(border)s;
    border-radius: 10px; padding: 3px 10px; color: %(text_secondary)s; font-size: 12px;
}
QLabel#chip[accent="true"] { color: %(accent)s; }
QLabel#dot { border-radius: 5px; }
QLineEdit, QSpinBox {
    background-color: %(bg_input)s; border: 1px solid %(border)s;
    border-radius: 6px; padding: 7px 9px; selection-background-color: %(accent)s;
    selection-color: #ffffff;
}
QLineEdit:focus, QSpinBox:focus { border: 1px solid %(accent)s; }
QLineEdit:disabled, QSpinBox:disabled {
    background-color: %(bg_elevated)s; color: %(text_muted)s;
}
QSpinBox::up-button, QSpinBox::down-button {
    width: 22px; border: none; border-left: 1px solid %(border)s;
    background: %(bg_elevated)s;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover { background: %(bg_hover)s; }
QSpinBox::up-button:pressed, QSpinBox::down-button:pressed { background: %(bg_pressed)s; }
QSpinBox::up-arrow { image: url(%(arrow_up)s); }
QSpinBox::down-arrow { image: url(%(arrow_down)s); }
QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px; border: 1px solid %(border)s;
    border-radius: 4px; background: %(bg_input)s;
}
QCheckBox::indicator:hover { border-color: %(accent)s; }
QCheckBox::indicator:checked { background: %(accent)s; border-color: %(accent)s; }
QCheckBox::indicator:disabled { background: %(bg_elevated)s; border-color: %(border_soft)s; }
QCheckBox::indicator:checked { image: url(%(check_url)s); }
QPushButton {
    background-color: %(bg_elevated)s; color: %(text_primary)s;
    border: 1px solid %(border)s; border-radius: 6px; padding: 8px 14px;
}
QPushButton:hover { background-color: %(bg_hover)s; }
QPushButton:pressed { background-color: %(bg_pressed)s; }
QPushButton:disabled { color: %(text_muted)s; border-color: %(border_soft)s; }
QPushButton#btnRun {
    background-color: %(green)s; color: #ffffff; border: none; font-weight: 700;
}
QPushButton#btnRun:hover { background-color: %(green_hover)s; }
QPushButton#btnRun:disabled { background-color: %(bg_elevated)s; color: %(text_muted)s; }
QPushButton#btnStop {
    background-color: %(red)s; color: #ffffff; border: none; font-weight: 700;
}
QPushButton#btnStop:hover { background-color: %(red_hover)s; }
QPushButton#btnStop:disabled { background-color: %(bg_elevated)s; color: %(text_muted)s; }
QPushButton#btnGhost { background-color: transparent; }
QPushButton#btnGhost:hover { background-color: %(bg_hover)s; }
QFrame#header, QFrame#statusbar { background-color: %(bg_surface)s; }
QFrame#hairline { background-color: %(border)s; border: none; }
QFrame#consolePanel {
    background-color: %(bg_elevated)s;
    border: 1px solid %(border)s; border-radius: 6px;
}
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical {
    background: %(bg_hover)s; border-radius: 5px; min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: %(text_muted)s; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QTextEdit#console {
    background-color: %(console_bg)s; color: #c9d1d9;
    border: none; padding: 10px;
}
QSplitter::handle { background: transparent; }
"""
        self.setStyleSheet(qss % {
            "bg_app": BG_APP, "bg_surface": BG_SURFACE,
            "bg_elevated": BG_ELEVATED, "bg_input": BG_INPUT,
            "bg_hover": BG_HOVER, "bg_pressed": BG_PRESSED,
            "border": BORDER, "border_soft": BORDER_SOFT,
            "text_primary": TEXT_PRIMARY, "text_secondary": TEXT_SECONDARY,
            "text_muted": TEXT_MUTED, "accent": ACCENT,
            "green": GREEN, "green_hover": GREEN_HOVER,
            "red": RED, "red_hover": RED_HOVER,
            "console_bg": CONSOLE_BG,
            "check_url": _asset_url("check.png"),
            "arrow_up": _asset_url("arrow-up.png"),
            "arrow_down": _asset_url("arrow-down.png"),
        })

    # ---- layout -----------------------------------------------------------

    def _build_header(self):
        """Top brand bar: logo, app name, version + platform chips."""
        QtCore, QtGui, QtWidgets = self.qt
        header = QtWidgets.QFrame()
        header.setObjectName("header")
        outer = QtWidgets.QVBoxLayout(header)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        row = QtWidgets.QFrame()
        row.setObjectName("header")
        hlay = QtWidgets.QHBoxLayout(row)
        hlay.setContentsMargins(PAD_PAGE, 12, PAD_PAGE, 12)
        hlay.setSpacing(0)

        self._build_logo(hlay)

        brand = QtWidgets.QVBoxLayout()
        brand.setSpacing(2)
        title = QtWidgets.QLabel(APP_NAME)
        title.setObjectName("appTitle")
        brand.addWidget(title)
        sub = QtWidgets.QLabel("Automated FTP server setup for Linux & Windows")
        sub.setObjectName("appSub")
        brand.addWidget(sub)
        hlay.addLayout(brand, 1)

        self._chip(hlay, "%s  ·  %s" % (self.platform.title(),
                                        self._platform_note()))
        hlay.addSpacing(8)
        self._chip(hlay, "v" + VERSION, accent=True)

        outer.addWidget(row)
        hairline = QtWidgets.QFrame()
        hairline.setObjectName("hairline")
        hairline.setFixedHeight(1)
        outer.addWidget(hairline)
        return header

    def _build_form(self):
        """Left panel: configuration form grouped into labeled sections."""
        QtCore, QtGui, QtWidgets = self.qt
        panel = QtWidgets.QScrollArea()
        panel.setObjectName("sidebar")
        panel.setWidgetResizable(True)
        panel.setFrameShape(QtWidgets.QFrame.NoFrame)
        panel.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self._form_canvas = panel
        self._form_scrollbar = panel.verticalScrollBar()

        body = QtWidgets.QWidget()
        body.setObjectName("formBody")
        lay = QtWidgets.QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 16, 0)
        lay.setSpacing(0)
        panel.setWidget(body)

        # ---- Credentials --------------------------------------------------
        self._section_label(lay, "Credentials")
        self._field_label(lay, "Username")
        self.var_user = QtWidgets.QLineEdit()
        lay.addWidget(self.var_user)
        lay.addSpacing(10)

        self._field_label(lay, "Password")
        pw_row = QtWidgets.QHBoxLayout()
        pw_row.setSpacing(PAD_ROW)
        self.var_password = self.entry_password = QtWidgets.QLineEdit()
        self.entry_password.setEchoMode(QtWidgets.QLineEdit.Password)
        pw_row.addWidget(self.entry_password, 1)
        self.btn_show = QtWidgets.QPushButton("Show")
        self.btn_show.setObjectName("btnGhost")
        self.btn_show.setFixedWidth(64)
        self.btn_show.clicked.connect(self.toggle_password)
        pw_row.addWidget(self.btn_show)
        lay.addLayout(pw_row)
        lay.addSpacing(6)

        self._hairline(lay)

        # ---- Network ------------------------------------------------------
        self._section_label(lay, "Network")
        self._field_label(lay, "Control port")
        self.var_control = QtWidgets.QSpinBox()
        self.var_control.setRange(1, 65535)
        self.var_control.setValue(21)
        lay.addWidget(self.var_control)
        lay.addSpacing(10)

        self._field_label(lay, "Passive range")
        pr_row = QtWidgets.QHBoxLayout()
        pr_row.setSpacing(PAD_ROW)
        self.var_pasv_min = QtWidgets.QSpinBox()
        self.var_pasv_min.setRange(1, 65535)
        self.var_pasv_min.setValue(30000)
        pr_row.addWidget(self.var_pasv_min, 1)
        to = QtWidgets.QLabel("to")
        to.setObjectName("muted")
        pr_row.addWidget(to)
        self.var_pasv_max = QtWidgets.QSpinBox()
        self.var_pasv_max.setRange(1, 65535)
        self.var_pasv_max.setValue(31000)
        pr_row.addWidget(self.var_pasv_max, 1)
        lay.addLayout(pr_row)
        lay.addSpacing(6)

        self._hairline(lay)

        # ---- Options ------------------------------------------------------
        self._section_label(lay, "Options")
        self.var_ftps = QtWidgets.QCheckBox("Enable FTPS (TLS/SSL)")
        self.var_ftps.setChecked(True)
        self.var_ftps.toggled.connect(self.on_option_change)
        lay.addWidget(self.var_ftps)
        lay.addSpacing(4)

        self.var_sftp = self.chk_sftp = QtWidgets.QCheckBox("SFTP (OpenSSH)")
        self.chk_sftp.toggled.connect(self.on_option_change)
        lay.addWidget(self.chk_sftp)
        lay.addSpacing(4)

        self.var_virtual = self.chk_virtual = QtWidgets.QCheckBox("Virtual users")
        lay.addWidget(self.chk_virtual)
        lay.addSpacing(4)

        self.var_ipv6 = self.chk_ipv6 = QtWidgets.QCheckBox("IPv6")
        lay.addWidget(self.chk_ipv6)
        lay.addSpacing(4)

        self.var_dry = QtWidgets.QCheckBox("Dry-run (no changes)")
        self.var_dry.toggled.connect(self.on_option_change)
        lay.addWidget(self.var_dry)
        lay.addSpacing(4)

        self.var_uninstall = QtWidgets.QCheckBox("Uninstall")
        self.var_uninstall.toggled.connect(self.on_option_change)
        lay.addWidget(self.var_uninstall)
        lay.addSpacing(4)

        note = QtWidgets.QLabel("FTPS auto-generates a self-signed certificate. "
                                "Virtual users & IPv6 are Linux-only.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        lay.addWidget(note)

        self._hairline(lay)

        # ---- Actions ------------------------------------------------------
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(PAD_ROW)
        self.btn_run = QtWidgets.QPushButton("Run")
        self.btn_run.setObjectName("btnRun")
        self.btn_run.clicked.connect(self.on_run)
        btn_row.addWidget(self.btn_run, 1)
        self.btn_stop = QtWidgets.QPushButton("Stop")
        self.btn_stop.setObjectName("btnStop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.on_stop)
        btn_row.addWidget(self.btn_stop)
        self.btn_copy = QtWidgets.QPushButton("Copy command")
        self.btn_copy.setObjectName("btnGhost")
        self.btn_copy.clicked.connect(self.on_copy)
        btn_row.addWidget(self.btn_copy)
        lay.addLayout(btn_row)

        return panel

    def _build_output(self):
        """Right panel: bordered console with live color-coded output."""
        QtCore, QtGui, QtWidgets = self.qt
        panel = QtWidgets.QFrame()
        panel.setObjectName("consolePanel")
        v = QtWidgets.QVBoxLayout(panel)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        head = QtWidgets.QHBoxLayout()
        head.setContentsMargins(16, 10, 16, 10)
        dot = QtWidgets.QLabel()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet("background-color: %s; border-radius: 5px;" % ACCENT)
        head.addWidget(dot)
        title = QtWidgets.QLabel("Console")
        title.setObjectName("consoleTitle")
        head.addWidget(title)
        head.addSpacing(8)
        sub = QtWidgets.QLabel("live output")
        sub.setObjectName("muted")
        head.addWidget(sub)
        head.addStretch(1)
        v.addLayout(head)

        hairline = QtWidgets.QFrame()
        hairline.setObjectName("hairline")
        hairline.setFixedHeight(1)
        v.addWidget(hairline)

        self.txt = QtWidgets.QTextEdit()
        self.txt.setObjectName("console")
        self.txt.setReadOnly(True)
        self.txt.setFont(QtGui.QFont(self.mono_font[0], 9))
        self.txt.setLineWrapMode(QtWidgets.QTextEdit.WidgetWidth)
        v.addWidget(self.txt, 1)
        return panel

    def _build_statusbar(self):
        """Bottom bar: status dot + status text."""
        QtCore, QtGui, QtWidgets = self.qt
        bar = QtWidgets.QFrame()
        bar.setObjectName("statusbar")
        v = QtWidgets.QVBoxLayout(bar)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        hairline = QtWidgets.QFrame()
        hairline.setObjectName("hairline")
        hairline.setFixedHeight(1)
        v.addWidget(hairline)

        inner = QtWidgets.QHBoxLayout()
        inner.setContentsMargins(PAD_PAGE, 8, PAD_PAGE, 8)
        inner.setSpacing(PAD_ROW)
        self._dot = QtWidgets.QLabel()
        self._dot.setObjectName("dot")
        self._dot.setFixedSize(10, 10)
        self._dot_color = TEXT_MUTED
        self._dot.setStyleSheet("background-color: %s; border-radius: 5px;" % TEXT_MUTED)
        inner.addWidget(self._dot)
        self.lbl_status = QtWidgets.QLabel("Ready")
        inner.addWidget(self.lbl_status, 1)
        self.lbl_platform = QtWidgets.QLabel(self._platform_note())
        self.lbl_platform.setObjectName("muted")
        self.lbl_platform.setAlignment(
            QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        inner.addWidget(self.lbl_platform)
        v.addLayout(inner)
        return bar

    def _set_defaults(self):
        self.append_output("== %s v%s ==" % (APP_NAME, VERSION), "banner")
        self.append_output("Detected platform: %s" % self.platform.upper(), "info")
        self.append_output("Backend: %s" % (LINUX_SCRIPT if self.platform == "linux"
                                            else WINDOWS_SCRIPT), "out")
        if self.platform == "linux":
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                self.append_output("Running as root (elevation not needed).", "ok")
            elif shutil.which("pkexec"):
                self.append_output("Not root - installs will be elevated via pkexec.", "note")
            else:
                self.append_output("Not root and pkexec not found - run the GUI with sudo.", "warn")
        elif self.platform == "windows":
            if is_admin_windows():
                self.append_output("Running as Administrator.", "ok")
            else:
                self.append_output("Not Administrator - installs will trigger a UAC prompt.", "note")
        self.append_output("Fill in the fields above and press Run.", "out")

    # ---- helpers ----------------------------------------------------------

    def _platform_note(self):
        if self.platform == "linux":
            return "vsftpd (Ubuntu/Debian)"
        if self.platform == "windows":
            return "IIS FTP Server"
        return "unsupported platform"

    def toggle_password(self):
        QtWidgets = self.qt[2]
        if self.entry_password.echoMode() == QtWidgets.QLineEdit.Password:
            self.entry_password.setEchoMode(QtWidgets.QLineEdit.Normal)
            self.btn_show.setText("Hide")
        else:
            self.entry_password.setEchoMode(QtWidgets.QLineEdit.Password)
            self.btn_show.setText("Show")

    def on_option_change(self):
        # Disable form fields that do not apply to uninstall / dry-run
        mode = "uninstall" if self.var_uninstall.isChecked() else \
               ("dry" if self.var_dry.isChecked() else "normal")
        enabled = mode == "normal"
        self.entry_password.setEnabled(enabled)
        self.btn_show.setEnabled(enabled)
        if self.platform == "linux":
            # Virtual users and IPv6 are Linux-only; SFTP works on both.
            self.chk_virtual.setEnabled(enabled)
            self.chk_ipv6.setEnabled(enabled)

    def _collect_opts(self):
        return {
            "user": self.var_user.text().strip(),
            "password": self.var_password.text(),
            "ftps": self.var_ftps.isChecked(),
            "sftp": self.var_sftp.isChecked(),
            "virtual_users": self.var_virtual.isChecked(),
            "ipv6": self.var_ipv6.isChecked(),
            "control_port": str(self.var_control.value()),
            "pasv_min": str(self.var_pasv_min.value()),
            "pasv_max": str(self.var_pasv_max.value()),
            "dry_run": self.var_dry.isChecked(),
            "uninstall": self.var_uninstall.isChecked(),
            "yes": self.var_uninstall.isChecked(),  # GUI click == explicit consent
        }

    def _validate(self, opts):
        for name in ("control_port", "pasv_min", "pasv_max"):
            try:
                val = int(opts[name])
            except ValueError:
                return "Invalid %s: '%s' is not a number." % (name, opts[name])
            if not 1 <= val <= 65535:
                return "%s must be between 1 and 65535." % name
        if int(opts["pasv_min"]) > int(opts["pasv_max"]):
            return "Passive min (%s) cannot be greater than max (%s)." % (
                opts["pasv_min"], opts["pasv_max"])
        if not opts["uninstall"] and not opts["dry_run"]:
            if not opts["user"]:
                return "Username is required."
            if not opts["password"]:
                return ("Password is required - leaving it empty triggers interactive "
                        "prompts the GUI cannot answer.")
        return None

    # ---- actions ----------------------------------------------------------

    def on_run(self):
        if self.proc is not None:
            self.append_output("A process is already running - press Stop first.", "warn")
            return
        opts = self._collect_opts()
        err = self._validate(opts)
        if err:
            self.append_output("ERROR: " + err, "err")
            self.set_status("Check the form")
            return

        cmd, display = build_command(self.platform, opts)
        if cmd is None:
            self.append_output("ERROR: " + display, "err")
            self.set_status("Cannot run")
            return

        self.append_output("$ " + display, "note")
        if opts.get("password"):
            self.append_output("Password delivered via FTP_SERVER_PASSWORD env var "
                               "(never on the command line).", "note")
        self.append_output("--- started ---", "banner")
        self.set_status("Running...")
        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)

        if self.platform == "windows" and not is_admin_windows():
            self.append_output("Elevating via UAC - follow the prompt; "
                               "the installer runs in its own console window.", "note")
            # The elevated child inherits this process's environment, so the
            # password reaches the script without appearing on the command line.
            if opts.get("password"):
                os.environ["FTP_SERVER_PASSWORD"] = opts["password"]
                elevate_windows(cmd)
                # The elevated child captured the environment at spawn, so the
                # secret must not linger for later (password-less) runs.
                os.environ.pop("FTP_SERVER_PASSWORD", None)
            else:
                elevate_windows(cmd)
            self.set_status("Elevated launch requested")
            self.btn_run.setEnabled(True)
            self.btn_stop.setEnabled(False)
            return

        # Start the process here (main thread) so the self.proc guard is reliable
        # against fast double-clicks on Run.
        self.stop_requested = False
        env = None
        if opts.get("password"):
            env = dict(os.environ)
            env["FTP_SERVER_PASSWORD"] = opts["password"]
        try:
            # Note: Windows PowerShell 5.1 pipes output in the OEM code page;
            # UTF-8 decoding is safe because the backend scripts emit ASCII only.
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, encoding="utf-8", errors="replace", env=env)
        except Exception as exc:
            self.append_output("ERROR: could not start process: %s" % exc, "err")
            self._finish()
            return
        self.proc = proc
        thread = threading.Thread(target=self._run_process, args=(proc,), daemon=True)
        thread.start()

    def _run_process(self, proc):
        try:
            for raw in proc.stdout:
                if self.stop_requested:
                    proc.terminate()
                    break
                self._ui(lambda r=raw: self.append_output(r.rstrip("\n")))
        except Exception:
            pass
        proc.wait()
        code = proc.returncode
        self.proc = None
        self._ui(lambda: self.append_output(
            "--- finished (exit code %s) ---" % code,
            "ok" if code == 0 else "err"))
        self._finish()

    def _finish(self):
        self._ui(lambda: (self.btn_run.setEnabled(True),
                          self.btn_stop.setEnabled(False),
                          self.set_status("Done")))

    def on_stop(self):
        self.stop_requested = True
        self.append_output("Stop requested...", "warn")
        # Terminate immediately — the reader thread may be blocked on a
        # long-running/quiet process (e.g. PowerShell buffering output), so
        # waiting for the next output line would never arrive.
        if self.proc is not None:
            try:
                self.proc.terminate()
            except Exception:
                pass

    def on_copy(self):
        QtWidgets = self.qt[2]
        opts = self._collect_opts()
        cmd, display = build_command(self.platform, opts)
        if cmd is not None:
            QtWidgets.QApplication.clipboard().setText(display)
            self.append_output("Command copied to clipboard.", "ok")
            if opts.get("password"):
                self.append_output(
                    "The password is NOT in the copied command - set "
                    "FTP_SERVER_PASSWORD or run it interactively.", "note")
            self.set_status("Copied")

    def _shutdown(self):
        self.stop_requested = True
        if self.proc is not None:
            try:
                self.proc.terminate()
            except Exception:
                pass

    def on_close(self):
        self._shutdown()
        self.close()

    def closeEvent(self, event):
        self._shutdown()
        event.accept()

    # ---- output plumbing --------------------------------------------------

    def _ui(self, fn):
        """Schedule a function on the Qt main thread (thread-safe).

        Worker threads call this to append output / update controls; the
        queued signal delivers the callable on the GUI thread. If the signal
        is unavailable (PyQt5 missing or a pure-logic test stub), run inline.
        The emit is guarded: if the window is closed mid-run the C++ object
        is gone and emitting raises — the worker thread must never die.
        """
        if self._ui_signal is not None:
            try:
                self._ui_signal.emit(fn)
            except Exception:
                pass
        else:
            try:
                fn()
            except Exception:
                pass

    def set_status(self, text):
        self.lbl_status.setText(text)
        color = STATUS_COLORS.get(text.lower().strip(), TEXT_SECONDARY)
        self._dot_color = color
        try:
            self._dot.setStyleSheet("background-color: %s; border-radius: 5px;" % color)
        except Exception:
            pass

    def append_output(self, text, tag=None):
        """Append a line to the output pane (must run on the Qt thread)."""
        if not text:
            return
        # Strip ANSI CSI sequences (colors, cursor moves, erase-line, ...).
        line = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
        if tag is None:
            tag = self._classify(line)
        color, weight = self.TAG_STYLE.get(tag, self.TAG_STYLE["out"])
        QtGui = self.qt[1]
        cursor = self.txt.textCursor()
        cursor.movePosition(QtGui.QTextCursor.End)
        fmt = QtGui.QTextCharFormat()
        fmt.setForeground(QtGui.QColor(color))
        if weight == "italic":
            fmt.setFontItalic(True)
        elif weight == "bold":
            fmt.setFontWeight(QtGui.QFont.Bold)
        cursor.insertText(line + "\n", fmt)
        self.txt.setTextCursor(cursor)
        self.txt.ensureCursorVisible()

    @staticmethod
    def _classify(line):
        if re.search(r"\[X\]|\u2717|ERROR", line):
            return "err"
        if re.search(r"\[!\]|\u26a0|WARN", line):
            return "warn"
        if re.search(r"\[OK\]|\u2713|OK:", line):
            return "ok"
        if re.search(r"dry-run|DRY:", line):
            return "dry"
        if re.search(r"\[launcher\]|\[gui\]|\$ ", line):
            return "note"
        if re.search(r"^=+|BANNER|^--- ", line):
            return "banner"
        if re.search(r"\u2139|INFO:", line):
            return "info"
        return "out"


def _load_qt():
    """Return the PyQt5 modules or exit with a helpful message."""
    if not _QT_AVAILABLE:  # pragma: no cover
        raise SystemExit(
            "PyQt5 is not available.\n"
            "Install it with:      pip install PyQt5\n"
            "(Debian/Ubuntu:       sudo apt install python3-pyqt5)\n"
            "Or use the CLI launcher:  ./ftp-server --help")
    return QtCore, QtGui, QtWidgets


def main():
    QtCore, QtGui, QtWidgets = _load_qt()
    if hasattr(QtCore.Qt, "AA_EnableHighDpiScaling"):
        try:
            QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
        except Exception:
            pass
    qapp = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    try:
        qapp.setStyle(QtWidgets.QStyleFactory.create("Fusion"))
    except Exception:
        pass
    qapp.setQuitOnLastWindowClosed(True)
    window = FTPInstallerGUI()
    window.show()
    return qapp.exec_()


if __name__ == "__main__":
    sys.exit(main())
