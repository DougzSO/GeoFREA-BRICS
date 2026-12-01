"""ONS parquet to CSV: conversion core and CSV-manifest verifier. Synthetic data, no parquet reader."""
import csv
import hashlib
from datetime import datetime
from pathlib import Path

import pytest

from gfb.acquisition import ons_csv

REPO = Path(__file__).resolve().parents[1]
GIB = 1024 ** 3
COLUMNS = {"din_instante": "timestamp[ns]", "ceg": "string", "nom_usina": "string", "val_geracao": "string"}
SPEC = {
    "year": 2023, "source_subdir": "raw_new/ons", "source_manifest": "manifests/ons.csv",
    "file_pattern": "GEN_{year}_{month:02d}.parquet", "columns": COLUMNS, "time_column": "din_instante",
    "value_column": "val_geracao", "distinct_columns": ["ceg"], "batch_rows": 2, "min_free_gb": 1.0,
    "note": "converted by this study",
}
VERSIONS = {"python": "3.11.9", "pyarrow": "24.0.0"}


def month_rows(month: int) -> list[list]:
    return [
        [datetime(2023, month, 1, 0), "UTE.GN.XX.000001-1", 'Plant, "A"', "10.50000000"],
        [datetime(2023, month, 1, 1), "UTE.GN.XX.000001-1", 'Plant, "A"', ""],
        [datetime(2023, month, 2, 0), "007", "Usina Água", "-0.25"],
    ]


class Reader:
    """Stands for the parquet reader: the rows of each source file are held in memory."""

    def __init__(self, rows=None, schema=None, num_rows=None):
        self.rows = rows or {}
        self.schema = schema or list(COLUMNS.items())
        self.num_rows = num_rows
        self.opened = []

    def __call__(self, path: Path, batch_rows: int) -> ons_csv.SourceTable:
        self.opened.append(path.name)
        month = int(path.stem[-2:])
        rows = self.rows.get(month, month_rows(month))
        batches = [[list(c) for c in zip(*rows[i:i + batch_rows])] for i in range(0, len(rows), batch_rows)]
        n = len(rows) if self.num_rows is None else self.num_rows
        return ons_csv.SourceTable(self.schema, n, lambda: iter(batches))


@pytest.fixture()
def root(tmp_path):
    data = tmp_path / "data"
    (data / "raw_new" / "ons").mkdir(parents=True)
    (data / "manifests").mkdir()
    rows = []
    for month in range(1, 13):
        name = f"GEN_2023_{month:02d}.parquet"
        body = f"synthetic {month}".encode()
        (data / "raw_new" / "ons" / name).write_bytes(body)
        rows.append({"dest": f"ons/{name}", "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                     "license": "CC BY"})
    write_csv(data / "manifests" / "ons.csv", rows)
    return data


def write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def plenty() -> dict:
    return {"free": 4 * GIB, "peak_working_set": 100, "peak_commit": 120}


def run(root, out, reader=None, probe=plenty):
    return ons_csv.convert(SPEC, root, out, reader or Reader(), VERSIONS, probe=probe)


def test_convert_writes_the_twelve_months_with_verbatim_values(root, tmp_path):
    out = tmp_path / "out"
    before = {p.name: p.read_bytes() for p in (root / "raw_new" / "ons").iterdir()}
    report = run(root, out)
    manifest = read_csv(out / ons_csv.MANIFEST)
    assert [r["dest"] for r in manifest] == [f"GEN_2023_{m:02d}.csv" for m in range(1, 13)]
    got = read_csv(out / "GEN_2023_01.csv")
    assert got[0] == {"din_instante": "2023-01-01T00:00:00", "ceg": "UTE.GN.XX.000001-1",
                      "nom_usina": 'Plant, "A"', "val_geracao": "10.50000000"}
    assert got[1]["val_geracao"] == "" and got[2]["ceg"] == "007" and got[2]["nom_usina"] == "Usina Água"
    first = manifest[0]
    assert first["source"] == "raw_new/ons/GEN_2023_01.parquet" and first["rows"] == "3"
    assert first["value_sum"] == "10.25000000" and first["value_min"] == "-0.25" and first["license"] == "CC BY"
    assert '"val_geracao": 1' in first["empty_counts"] and '"val_geracao": 0' in first["null_counts"]
    assert first["sha256"] == hashlib.sha256((out / first["dest"]).read_bytes()).hexdigest()
    assert report["files"] == 12 and report["rows"] == 36 and report["peak_working_set_bytes"] == 100
    assert {p.name: p.read_bytes() for p in (root / "raw_new" / "ons").iterdir()} == before
    assert ons_csv.verify(SPEC, root, out) == {"files": 12, "rows": 36}


def test_a_null_value_is_written_empty_and_counted(root, tmp_path):
    rows = month_rows(1)
    rows[1][3] = None
    run(root, tmp_path / "out", Reader({1: rows}))
    first = read_csv(tmp_path / "out" / ons_csv.MANIFEST)[0]
    assert '"val_geracao": 1' in first["null_counts"] and '"val_geracao": 0' in first["empty_counts"]


@pytest.mark.parametrize("change", ["content", "missing_file", "missing_row"])
def test_a_source_problem_stops_before_any_file_is_read(root, tmp_path, change):
    target = root / "raw_new" / "ons" / "GEN_2023_12.parquet"
    if change == "content":
        target.write_bytes(b"synthetic 99")
    elif change == "missing_file":
        target.unlink()
    else:
        write_csv(root / "manifests" / "ons.csv", read_csv(root / "manifests" / "ons.csv")[:-1])
    reader = Reader()
    with pytest.raises(ons_csv.OnsError, match="GEN_2023_12"):
        run(root, tmp_path / "out", reader)
    assert reader.opened == [] and not (tmp_path / "out").exists()


def test_an_existing_output_folder_is_not_touched(root, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(ons_csv.OnsError, match="exists"):
        run(root, out)
    assert list(out.iterdir()) == []


def test_low_free_memory_stops_before_any_data_is_read(root, tmp_path):
    reader = Reader()
    with pytest.raises(ons_csv.OnsError, match="memory"):
        run(root, tmp_path / "out", reader, probe=lambda: {**plenty(), "free": GIB // 2})
    assert reader.opened == [] and not (tmp_path / "out").exists()


def bad_value(value):
    rows = month_rows(1)
    rows[0][3] = value
    return Reader({1: rows})


def mixed_missing():
    rows = month_rows(1)
    rows[2][3] = None
    return Reader({1: rows})


def outside_month():
    rows = month_rows(1)
    rows[2][0] = datetime(2023, 2, 1, 0)
    return Reader({1: rows})


@pytest.mark.parametrize("reader, message", [
    (Reader(schema=[*list(COLUMNS.items())[:-1], ("val_geracao", "double")]), "schema"),
    (bad_value("n/a"), "not a number"),
    (bad_value("nan"), "not a number"),
    (bad_value("1,5"), "not a number"),
    (mixed_missing(), "both null and empty"),
    (outside_month(), "outside"),
    (Reader(num_rows=4), "rows"),
])
def test_a_conversion_problem_leaves_no_manifest(root, tmp_path, reader, message):
    with pytest.raises(ons_csv.OnsError, match=message):
        run(root, tmp_path / "out", reader)
    assert not (tmp_path / "out" / ons_csv.MANIFEST).exists()


def rewrite_manifest(out: Path, change) -> None:
    rows = read_csv(out / ons_csv.MANIFEST)
    change(rows)
    write_csv(out / ons_csv.MANIFEST, rows)


def test_verify_detects_a_changed_file(root, tmp_path):
    out = tmp_path / "out"
    run(root, out)
    path = out / "GEN_2023_03.csv"
    path.write_bytes(path.read_bytes().replace(b"10.50000000", b"10.50000001"))
    with pytest.raises(ons_csv.OnsError, match="sha256"):
        ons_csv.verify(SPEC, root, out)


@pytest.mark.parametrize("old, new", [(b"10.50000000", b"10.50000001"), (b"Usina", b"Usino")])
def test_verify_rereads_the_content_even_when_the_hash_was_updated(root, tmp_path, old, new):
    out = tmp_path / "out"
    run(root, out)
    path = out / "GEN_2023_03.csv"
    path.write_bytes(path.read_bytes().replace(old, new))

    def update(rows):
        rows[2]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        rows[2]["bytes"] = str(path.stat().st_size)

    rewrite_manifest(out, update)
    with pytest.raises(ons_csv.OnsError, match="differs"):
        ons_csv.verify(SPEC, root, out)


@pytest.mark.parametrize("change, message", [
    (lambda rows: rows.pop(), "months"),
    (lambda rows: rows[0].update(dest="../GEN_2023_01.csv"), "relative"),
    (lambda rows: rows[0].update(source="/abs/GEN_2023_01.parquet"), "relative"),
    (lambda rows: rows[0].update(source_sha256="0" * 64), "source"),
    (lambda rows: rows[0].update(license=""), "license"),
    (lambda rows: rows[0].update(column_types="{}"), "schema"),
    (lambda rows: rows[0].update(null_counts=rows[0]["empty_counts"]), "counts"),
])
def test_verify_rejects_a_bad_manifest(root, tmp_path, change, message):
    out = tmp_path / "out"
    run(root, out)
    rewrite_manifest(out, change)
    with pytest.raises(ons_csv.OnsError, match=message):
        ons_csv.verify(SPEC, root, out)


def test_verify_rejects_an_unlisted_file(root, tmp_path):
    out = tmp_path / "out"
    run(root, out)
    (out / "extra.csv").write_text("x\n", encoding="utf-8")
    with pytest.raises(ons_csv.OnsError, match="extra.csv"):
        ons_csv.verify(SPEC, root, out)


def test_the_configured_entry_is_complete():
    spec = ons_csv.load_spec(REPO / "config" / "acquisition.yaml")
    names = ons_csv.expected_files(spec)
    assert len(names) == 12 and names[0] == "GERACAO_USINA-2_2023_01.parquet"
    needed = {"din_instante", "ceg", "id_ons", "nom_usina", "nom_tipousina", "nom_tipocombustivel", "val_geracao"}
    assert needed <= set(spec["columns"])
    assert spec["min_free_gb"] >= 1.0


def test_an_incomplete_entry_is_an_error(tmp_path):
    path = tmp_path / "acquisition.yaml"
    path.write_text("ons_generation: {year: 2023}\n", encoding="utf-8")
    with pytest.raises(ons_csv.OnsError, match="missing"):
        ons_csv.load_spec(path)
