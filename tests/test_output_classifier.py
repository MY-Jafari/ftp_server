"""Tests for console output classification and ANSI stripping."""

import pytest

CLASSIFY = pytest.mark.parametrize("line,expected", [
    # errors
    ("[X] something failed", "err"),
    ("ERROR: boom", "err"),
    ("✗ failed", "err"),
    # warnings
    ("[!] watch out", "warn"),
    ("⚠ caution", "warn"),
    ("WARN: something", "warn"),
    # success
    ("[OK] done", "ok"),
    ("✓ succeeded", "ok"),
    ("OK: fine", "ok"),
    # dry-run
    ("[dry-run] would install", "dry"),
    ("DRY: preview", "dry"),
    ("dry-run mode enabled", "dry"),
    # notes / commands
    ("[launcher] note", "note"),
    ("[gui] note", "note"),
    ("$ sudo ./script --flag", "note"),
    # banners
    ("================================================", "banner"),
    ("--- started ---", "banner"),
    ("BANNER: text", "banner"),
    # info
    ("ℹ info line", "info"),
    ("INFO: fetching", "info"),
    # plain output
    ("Path : C:\\ftp", "out"),
    ("Uploading file.txt", "out"),
    ("  42", "out"),
    # precedence: ERROR beats OK
    ("[OK] started, ERROR: ended", "err"),
    ("[X] fail / [OK] pass", "err"),
    # precedence: WARN beats INFO
    ("INFO: note [!] warning", "warn"),
    # empty / whitespace
    ("", "out"),
    ("   ", "out"),
])


class TestClassify:
    @CLASSIFY
    def test_tags(self, gui, line, expected):
        assert gui.FTPInstallerGUI._classify(line) == expected


class TestANSICleaning:
    @pytest.mark.parametrize("raw,clean", [
        ("\x1b[31mred\x1b[0m", "red"),
        ("\x1b[1;32mOK\x1b[0m", "OK"),
        ("a\x1b[2Jb", "ab"),
        ("no escapes here", "no escapes here"),
        ("\x1b[Kpartial", "partial"),
    ])
    def test_append_output_strips_ansi(self, gui, app, raw, clean):
        app.append_output(raw)
        last = app.txt.toPlainText().splitlines()[-1]
        assert last == clean

    def test_output_widget_stays_read_only(self, app):
        app.append_output("some line")
        assert app.txt.isReadOnly() is True
