"""Widget-level tests for the PyQt5 interface.

These exercise the *visual* layer while keeping behavior checks light; they
skip automatically when PyQt5 cannot create a window (e.g. on headless CI
without the offscreen platform plugin).
"""

import pytest


class TestConstruction:
    def test_window_title_and_geometry(self, app):
        assert app.platform.title() in app.windowTitle()
        assert app.width() >= 800
        assert app.height() >= 560

    def test_all_controls_exist(self, app):
        for name in ("var_user", "var_password", "entry_password", "btn_show",
                     "var_control", "var_pasv_min", "var_pasv_max",
                     "var_ftps", "chk_sftp", "var_sftp",
                     "chk_virtual", "var_virtual",
                     "chk_ipv6", "var_ipv6", "var_dry", "var_uninstall",
                     "btn_run", "btn_stop", "btn_copy",
                     "lbl_platform", "lbl_status", "txt"):
            assert hasattr(app, name), "missing control: %s" % name

    def test_default_values(self, app):
        assert app.var_user.text() == ""
        assert app.var_password.text() == ""
        assert app.var_control.value() == 21
        assert app.var_pasv_min.value() == 30000
        assert app.var_pasv_max.value() == 31000
        assert app.var_ftps.isChecked() is True
        assert app.var_sftp.isChecked() is False
        assert app.var_virtual.isChecked() is False
        assert app.var_ipv6.isChecked() is False
        assert app.var_dry.isChecked() is False
        assert app.var_uninstall.isChecked() is False

    def test_password_is_masked(self, app):
        assert app.entry_password.echoMode() == app.qt[2].QLineEdit.Password

    def test_sftp_label_does_not_say_linux_only(self, app):
        """SFTP works on both platforms; the label must not limit it."""
        assert "SFTP (OpenSSH)" in app.chk_sftp.text()
        assert "Linux" not in app.chk_sftp.text()

    def test_console_is_read_only(self, app):
        assert app.txt.isReadOnly() is True

    def test_status_default(self, app):
        assert app.lbl_status.text() == "Ready"


class TestPasswordToggle:
    def test_show_hide_round_trip(self, app):
        assert app.entry_password.echoMode() == app.qt[2].QLineEdit.Password
        assert app.btn_show.text() == "Show"

        app.toggle_password()
        assert app.entry_password.echoMode() == app.qt[2].QLineEdit.Normal
        assert app.btn_show.text() == "Hide"

        app.toggle_password()
        assert app.entry_password.echoMode() == app.qt[2].QLineEdit.Password
        assert app.btn_show.text() == "Show"


class TestOptionChange:
    def test_dry_run_disables_password_group(self, app):
        app.var_dry.setChecked(True)
        app.on_option_change()
        assert app.entry_password.isEnabled() is False
        assert app.btn_show.isEnabled() is False
        app.var_dry.setChecked(False)
        app.on_option_change()
        assert app.entry_password.isEnabled() is True

    def test_uninstall_disables_password_group(self, app):
        app.var_uninstall.setChecked(True)
        app.on_option_change()
        assert app.entry_password.isEnabled() is False
        app.var_uninstall.setChecked(False)
        app.on_option_change()
        assert app.entry_password.isEnabled() is True

    def test_normal_mode_enables_everything(self, app):
        app.var_dry.setChecked(False)
        app.var_uninstall.setChecked(False)
        app.on_option_change()
        assert app.entry_password.isEnabled() is True
        assert app.btn_show.isEnabled() is True

    def test_linux_only_toggles_disabled_on_linux(self, app):
        if app.platform != "linux":
            pytest.skip("Linux-only behaviour")
        app.var_dry.setChecked(True)
        app.on_option_change()
        assert app.chk_virtual.isEnabled() is False
        assert app.chk_ipv6.isEnabled() is False
        app.var_dry.setChecked(False)
        app.on_option_change()
        assert app.chk_virtual.isEnabled() is True

    def test_virtual_ipv6_untouched_on_windows(self, app):
        if app.platform == "linux":
            pytest.skip("Windows-only behaviour")
        app.var_uninstall.setChecked(True)
        app.on_option_change()
        assert app.chk_virtual.isEnabled() is True
        assert app.chk_ipv6.isEnabled() is True
        app.var_uninstall.setChecked(False)
        app.on_option_change()


class TestStatus:
    def test_status_text_updates(self, app):
        app.set_status("Running...")
        assert app.lbl_status.text() == "Running..."
        app.set_status("Ready")

    def test_status_dot_color_changes(self, app, gui):
        app.set_status("Done")
        assert app._dot_color.lower() == gui.GREEN_TEXT.lower()
        app.set_status("Ready")
        assert app._dot_color.lower() == gui.TEXT_SECONDARY.lower()

    def test_unknown_status_uses_neutral_color(self, app, gui):
        app.set_status("Some random status")
        assert app._dot_color.lower() == gui.TEXT_SECONDARY.lower()
        app.set_status("Ready")


class TestCollectOpts:
    def test_collects_form_values(self, app):
        app.var_user.setText(" alice ")
        app.var_password.setText("pw")
        app.var_ftps.setChecked(True)
        app.var_control.setValue(2121)
        try:
            opts = app._collect_opts()
            assert opts["user"] == "alice"          # stripped
            assert opts["password"] == "pw"
            assert opts["ftps"] is True
            assert opts["control_port"] == "2121"
            assert opts["pasv_min"] == "30000"
            assert opts["dry_run"] is False
            assert opts["uninstall"] is False
        finally:
            app.var_user.setText("")
            app.var_password.setText("")
            app.var_control.setValue(21)
            app.var_ftps.setChecked(True)

    def test_uninstall_implies_yes_consent(self, app):
        """GUI click on Uninstall == explicit consent (yes flag)."""
        app.var_uninstall.setChecked(True)
        opts = app._collect_opts()
        assert opts["uninstall"] is True
        assert opts["yes"] is True
        app.var_uninstall.setChecked(False)
        assert app._collect_opts()["yes"] is False

    def test_dry_run_flag_collected(self, app):
        app.var_dry.setChecked(True)
        assert app._collect_opts()["dry_run"] is True
        app.var_dry.setChecked(False)


class TestSidebarScrolling:
    def test_scrollbar_appears_when_shrunk(self, app):
        QtWidgets = app.qt[2]
        app.resize(960, 520)
        QtWidgets.QApplication.processEvents()
        assert app._form_scrollbar.maximum() > 0
        app.resize(960, 900)
        QtWidgets.QApplication.processEvents()
        assert app._form_scrollbar.maximum() == 0
