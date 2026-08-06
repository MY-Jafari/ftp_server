#!/usr/bin/env python3
"""build-release.py — Package a clean source distribution.

Only the explicit project sources listed in ALLOWED_TOP_LEVEL are included.
Anything else that appears in the project root — ``.git``, ``.freebuff/``
(app data / databases), ``__pycache__``, coverage output, stray files — is
rejected, so a polluted checkout can never leak into the release zip.

Produces, in the output directory:
  ftp-server-v<version>.zip      (Windows-friendly)
  ftp-server-v<version>.tar.gz   (Unix-friendly)

Usage:
  python build-release.py                  # version 2.0, output in ./dist
  python build-release.py --version 2.0.1
  python build-release.py --outdir releases
"""

import argparse
import os
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_VERSION = "2.0"

# The complete, explicit list of what belongs in a release. A directory is
# walked recursively; everything else in the project root fails the build.
ALLOWED_TOP_LEVEL = {
    "assets",                # GUI QSS images (checkmark, spinbox arrows)
    ".coveragerc",
    ".github",               # CI workflows
    ".gitattributes",
    ".gitignore",
    "LICENSE",
    "README.md",
    "build-release.py",
    "ftp-server",
    "ftp-server-gui.py",
    "ftp-server-linux.sh",
    "ftp-server-windows.ps1",
    "pytest.ini",
    "tests",
}

# Development artifacts / app data that are silently excluded even though
# they are not in the allowlist (they can never be part of a release).
SKIP_TOP_LEVEL = {
    ".git",
    ".freebuff",       # Freebuff desktop app data (db, settings) — never ship
    ".pytest_cache",
    ".vscode",
    "__pycache__",
    ".coverage",
    "coverage_html",
    "htmlcov",
    "dist",
    "gui-preview.png",          # local offscreen render previews (gitignored)
    "gui-preview-filled.png",
    "gui-preview.html",
}

# Never descend into these directories, even inside an allowed one.
SKIP_DIRS = SKIP_TOP_LEVEL | {"venv", ".venv", "env"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def is_coverage_file(name):
    return name == ".coverage" or name.startswith(".coverage.")


def iter_release_files():
    """Yield (relative_path, absolute_path) for every file to ship."""
    for entry in sorted(ROOT.iterdir(), key=lambda p: p.name.lower()):
        if entry.name in SKIP_TOP_LEVEL or is_coverage_file(entry.name):
            continue
        if entry.name not in ALLOWED_TOP_LEVEL:
            raise SystemExit(
                "ERROR: unexpected top-level entry %r — refusing to package it.\n"
                "  Only these are allowed: %s\n"
                "  Move stray files (databases, archives, app data) out of the "
                "project root or add them to .gitignore." % (
                    entry.name, ", ".join(sorted(ALLOWED_TOP_LEVEL))))
        if entry.is_file():
            yield entry.name, entry
        elif entry.is_dir():
            for path in sorted(entry.rglob("*")):
                if any(part in SKIP_DIRS for part in path.parts[1:]):
                    continue
                if path.is_file() and path.suffix not in SKIP_SUFFIXES \
                        and not any(part.startswith(".coverage")
                                    for part in path.parts):
                    yield path.relative_to(ROOT).as_posix(), path


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", default=DEFAULT_VERSION,
                        help="version string used in the archive name (default: %(default)s)")
    parser.add_argument("--outdir", default=str(ROOT / "dist"),
                        help="output directory (default: ./dist)")
    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    prefix = "ftp-server-v%s" % args.version
    files = list(iter_release_files())
    if not files:
        raise SystemExit("ERROR: no files to package.")

    zip_path = outdir / (prefix + ".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, abs_path in files:
            zf.write(abs_path, prefix + "/" + rel)
    print("Wrote %s (%d files)" % (zip_path, len(files)))

    tar_path = outdir / (prefix + ".tar.gz")
    with tarfile.open(tar_path, "w:gz") as tf:
        for rel, abs_path in files:
            info = tf.gettarinfo(str(abs_path), arcname=prefix + "/" + rel)
            with open(abs_path, "rb") as fh:
                tf.addfile(info, fh)
    print("Wrote %s" % tar_path)

if __name__ == "__main__":
    main()
