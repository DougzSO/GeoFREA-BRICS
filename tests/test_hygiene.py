"""Rule 7 and the no-hardcoded-path rule, checked by grep over the package."""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "gfb"
FILES = list(SRC.rglob("*.py"))


def test_no_import_of_source_a_or_geofrea_thesis():
    bad = re.compile(r"^\s*(from|import)\s+(src\b|geoworld|geofrea)", re.I | re.M)
    assert FILES and not [f for f in FILES if bad.search(f.read_text(encoding="utf-8"))]


def test_no_hardcoded_data_paths_or_drive_letters():
    pat = re.compile(r"[A-Za-z]:\\\\|[A-Za-z]:/(Douglas|Users)|DOUTORADO|GeoFREA_data", re.I)
    offenders = [f.name for f in FILES if pat.search(f.read_text(encoding="utf-8"))]
    assert offenders == []
