"""Tests for ``build-release.py`` — the clean source-distribution builder.

Verifies the explicit allowlist behaviour: junk (``.freebuff`` app data,
coverage output, caches) never enters the archives, and unexpected stray
files in the project root fail the build instead of being silently shipped.
"""

import importlib.util
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def build():
    """Load ``build-release.py`` by file path (dash-safe import)."""
    spec = importlib.util.spec_from_file_location("build_release_under_test",
                                                  ROOT / "build-release.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def fake_project(tmp_path, monkeypatch, build):
    """A fake project root with allowed sources plus junk and a stray file."""
    for name in ("README.md", "ftp-server", "pytest.ini"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("x", encoding="utf-8")
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text("x", encoding="utf-8")

    (tmp_path / ".freebuff").mkdir()
    (tmp_path / ".freebuff" / "desktop-v2.db").write_text("PRIVATE", encoding="utf-8")
    (tmp_path / ".freebuff" / "settings.json").write_text("{}", encoding="utf-8")
    (tmp_path / ".coverage").write_text("cov", encoding="utf-8")
    (tmp_path / ".coverage.local").write_text("cov2", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "x.pyc").write_text("pyc", encoding="utf-8")
    # Nested skip dirs inside allowed directories must be pruned while walking.
    (tmp_path / "tests" / "venv" / "lib").mkdir(parents=True)
    (tmp_path / "tests" / "venv" / "lib" / "x.py").write_text("x", encoding="utf-8")
    (tmp_path / "tests" / "__pycache__").mkdir()
    (tmp_path / "tests" / "__pycache__" / "x.pyc").write_text("pyc", encoding="utf-8")
    # A skip-listed editor dir is silently excluded (not an error).
    (tmp_path / ".vscode").mkdir()
    (tmp_path / ".vscode" / "settings.json").write_text("{}", encoding="utf-8")
    (tmp_path / "stray-secret.db").write_text("PRIVATE", encoding="utf-8")

    monkeypatch.setattr(build, "ROOT", tmp_path)
    return tmp_path


class TestStrictAllowlist:
    def test_stray_file_fails_the_build(self, build, fake_project, tmp_path):
        """Unknown top-level entries must abort, not ship."""
        with pytest.raises(SystemExit) as exc:
            list(build.iter_release_files())
        assert "unexpected top-level entry" in str(exc.value)
        assert "stray-secret.db" in str(exc.value)


class TestSilentlySkipped:
    """Skip-listed / coverage / nested-pruned entries never reach the archive."""

    def test_silently_skipped_entries_do_not_fail_or_ship(self, build, fake_project, tmp_path, monkeypatch):
        (fake_project / "stray-secret.db").unlink()
        out = tmp_path.parent / "release-out2"
        monkeypatch.setattr(sys, "argv",
                            ["build-release.py", "--outdir", str(out),
                             "--version", "9.9"])
        build.main()
        names = zipfile.ZipFile(out / "ftp-server-v9.9.zip").namelist()
        for bad in (".coverage", "coverage.local", "__pycache__", "venv",
                    ".vscode", ".freebuff"):
            assert not any(bad in n for n in names), bad
        # The allowed files still ship.
        assert "ftp-server-v9.9/tests/test_x.py" in names


class TestSpecialEntry:
    def test_neither_file_nor_dir_entry_is_skipped(self, build, monkeypatch):
        """An allowed entry that is neither a file nor a dir (e.g. a dangling
        symlink) must be skipped, not crash the walk."""
        class FakePath:
            name = "assets"   # allowed top-level name, but not a real entry

            def is_file(self):
                return False

            def is_dir(self):
                return False

        class FakeRoot:
            def iterdir(self):
                return [FakePath()]

        monkeypatch.setattr(build, "ROOT", FakeRoot())
        assert list(build.iter_release_files()) == []


class TestNoFilesError:
    def test_empty_project_aborts(self, build, tmp_path, monkeypatch):
        """A project root with no allowed files must fail loudly (line 113)."""
        empty = tmp_path / "empty-root"
        empty.mkdir()
        out = tmp_path / "release-out-empty"
        monkeypatch.setattr(build, "ROOT", empty)
        monkeypatch.setattr(sys, "argv",
                            ["build-release.py", "--outdir", str(out)])
        with pytest.raises(SystemExit) as exc:
            build.main()
        assert "no files to package" in str(exc.value)


class TestCleanArchive:
    def test_archive_contains_only_allowed_sources(self, build, fake_project, tmp_path, monkeypatch):
        (fake_project / "stray-secret.db").unlink()
        out = tmp_path.parent / "release-out"  # must live outside the project root
        monkeypatch.setattr(sys, "argv",
                            ["build-release.py", "--outdir", str(out),
                             "--version", "9.9"])
        build.main()
        zip_path = out / "ftp-server-v9.9.zip"
        assert zip_path.exists()
        names = zipfile.ZipFile(zip_path).namelist()
        assert "ftp-server-v9.9/README.md" in names
        assert "ftp-server-v9.9/tests/test_x.py" in names
        assert "ftp-server-v9.9/.github/workflows/ci.yml" in names
        # Junk must never appear: app data, git, caches, coverage, stray file.
        for bad in (".freebuff", "desktop-v2.db", "settings.json",
                    ".coverage", "__pycache__", ".git/", "stray-secret.db"):
            assert not any(bad in n for n in names), bad
        # Both archive formats are produced.
        assert (out / "ftp-server-v9.9.tar.gz").exists()
