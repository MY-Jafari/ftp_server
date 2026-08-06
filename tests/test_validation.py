"""Tests for ``FTPInstallerGUI._validate`` (pure validation logic).

``_validate`` never touches ``self``, so it is exercised directly on a
``None`` instance.
"""

import pytest

VALID = {
    "user": "alice", "password": "s3cret", "control_port": "21",
    "pasv_min": "30000", "pasv_max": "31000",
    "dry_run": False, "uninstall": False,
}


@pytest.fixture()
def validate(gui):
    return gui.FTPInstallerGUI._validate


class TestPortValidation:
    @pytest.mark.parametrize("port", ["1", "21", "2121", "65535"])
    def test_valid_ports(self, validate, port):
        opts = dict(VALID, control_port=port)
        assert validate(None, opts) is None

    @pytest.mark.parametrize("port", ["0", "-1", "65536", "99999", "abc", "", "21.5"])
    def test_invalid_control_port(self, validate, port):
        err = validate(None, dict(VALID, control_port=port))
        assert err is not None
        assert "control_port" in err

    @pytest.mark.parametrize("port", [" 21", "21 ", "  21  "])
    def test_surrounding_whitespace_tolerated(self, validate, port):
        """Python's int() tolerates surrounding whitespace — documented behaviour."""
        assert validate(None, dict(VALID, control_port=port)) is None

    @pytest.mark.parametrize("key", ["pasv_min", "pasv_max"])
    @pytest.mark.parametrize("value", ["0", "-5", "70000", "x", ""])
    def test_invalid_passive_port(self, validate, key, value):
        opts = dict(VALID)
        opts[key] = value
        err = validate(None, opts)
        assert err is not None
        assert key in err

    def test_passive_min_equal_max_is_valid(self, validate):
        assert validate(None, dict(VALID, pasv_min="31000", pasv_max="31000")) is None

    def test_passive_min_greater_than_max_rejected(self, validate):
        err = validate(None, dict(VALID, pasv_min="32000", pasv_max="31000"))
        assert err is not None
        assert "greater than max" in err


class TestCredentialsRules:
    def test_username_required_in_normal_mode(self, validate):
        err = validate(None, dict(VALID, user=""))
        assert err is not None
        assert "Username" in err

    def test_password_required_in_normal_mode(self, validate):
        err = validate(None, dict(VALID, password=""))
        assert err is not None
        assert "Password" in err

    def test_both_required(self, validate):
        err = validate(None, dict(VALID, user="", password=""))
        assert err is not None

    def test_whitespace_only_username_stripped_by_collector(self, validate, app):
        """Trimming happens in _collect_opts; _validate only sees clean input."""
        app.var_user.setText("   ")
        assert app._collect_opts()["user"] == ""
        assert validate(None, dict(VALID, user="")) is not None
        app.var_user.setText("")

    def test_dry_run_allows_missing_credentials(self, validate):
        opts = dict(VALID, user="", password="", dry_run=True)
        assert validate(None, opts) is None

    def test_uninstall_allows_missing_credentials(self, validate):
        opts = dict(VALID, user="", password="", uninstall=True)
        assert validate(None, opts) is None

    def test_dry_run_with_credentials_is_valid(self, validate):
        assert validate(None, VALID) is None

    def test_valid_username_passes(self, validate):
        for name in ["alice", "user_123", "A_B9"]:
            assert validate(None, dict(VALID, user=name)) is None


class TestBoundaryNotes:
    def test_username_charset_left_to_backend(self, validate):
        """Documented boundary: the GUI quotes safely and the backend scripts
        enforce the [a-zA-Z0-9_] username charset; the GUI itself accepts any
        non-empty string."""
        err = validate(None, dict(VALID, user="a;b"))
        assert err is None  # passes GUI validation -> backend rejects safely
