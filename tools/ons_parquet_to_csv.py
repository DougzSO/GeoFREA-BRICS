"""Convert the ONS monthly parquet files to CSV. Run with an interpreter that has ``pyarrow``.

``pyarrow`` is not a dependency of the project: this script needs only it and the standard library, and uses
the conversion core of ``gfb.acquisition.ons_csv`` (see there for the commands and the CSV format)::

    <converter python> tools/ons_parquet_to_csv.py --spec SPEC.json --data-root DIR --out-dir NEW_DIR
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pyarrow as pa
import pyarrow.parquet as pq

from gfb.acquisition import ons_csv


def open_parquet(path: Path, batch_rows: int) -> ons_csv.SourceTable:
    handle = pq.ParquetFile(path)
    schema = handle.schema_arrow

    def batches():
        for batch in handle.iter_batches(batch_size=batch_rows, use_threads=False):
            columns = []
            for column in batch.columns:
                if pa.types.is_timestamp(column.type):
                    column = column.cast(pa.timestamp("s"), safe=True)     # raises on a fraction of a second
                columns.append(column.to_pylist())
            yield columns

    return ons_csv.SourceTable([(f.name, str(f.type)) for f in schema], handle.metadata.num_rows, batches)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Convert the ONS monthly parquet files to CSV.")
    ap.add_argument("--spec", type=Path, required=True, help="JSON written by 'ons_csv spec'")
    ap.add_argument("--data-root", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True, help="new folder; nothing is overwritten")
    a = ap.parse_args(argv)
    spec = json.loads(a.spec.read_text(encoding="utf-8"))
    versions = {"python": platform.python_version(), "pyarrow": pa.__version__}
    report = ons_csv.convert(spec, a.data_root, a.out_dir, open_parquet, versions)
    print(json.dumps(report, indent=1), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
