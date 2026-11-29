"""Rule 7 and the no-local-path rule, checked by grep over the package and the tracked files."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "gfb"
FILES = list(SRC.rglob("*.py"))
# A drive letter followed by a slash of either kind (one is enough), or a Users folder.
LOCAL_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|[\\/]Users[\\/]", re.IGNORECASE)


def test_no_import_of_source_a_or_geofrea_thesis():
    bad = re.compile(r"^\s*(from|import)\s+(src\b|geoworld|geofrea)", re.I | re.M)
    assert FILES and not [f for f in FILES if bad.search(f.read_text(encoding="utf-8"))]


def test_no_hardcoded_data_paths_or_drive_letters():
    pat = re.compile(r"[A-Za-z]:\\\\|[A-Za-z]:/(Douglas|Users)|DOUTORADO|GeoFREA_data", re.I)
    offenders = [f.name for f in FILES if pat.search(f.read_text(encoding="utf-8"))]
    assert offenders == []


def test_no_local_paths_in_tracked_text_files():
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True)
    names = [n for n in listed.stdout.decode("utf-8").split("\0") if n]
    assert names
    offenders = []  # file:line only, so that a failure never prints the line itself
    for name in names:
        path = ROOT / name
        if path == Path(__file__).resolve():
            continue
        data = path.read_bytes()
        if b"\0" in data:  # binary file
            continue
        lines = data.decode("utf-8", errors="replace").split("\n")
        offenders += [f"{name}:{i}" for i, line in enumerate(lines, 1) if LOCAL_PATH.search(line)]
    assert offenders == []
