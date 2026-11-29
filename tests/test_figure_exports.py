import csv
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from gfb.figures import style


class DummyFigures:
    out_dir = "manuscript"
    dpi = 100


class DummySettings:
    figures = DummyFigures()

    def __init__(self, root):
        self.root = root

    def data_dir(self, name):
        return self.root / name


def test_save_writes_png_and_pdf_only(tmp_path):
    settings = DummySettings(tmp_path)
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    result = style.save(settings, fig, "sample")
    out = tmp_path / "figures" / "manuscript"
    assert result == out / "png" / "sample.png"
    assert (out / "png" / "sample.png").is_file()
    assert (out / "pdf" / "sample.pdf").is_file()
    assert not (out / "sample.svg").exists()


def test_write_csv_quotes_commas_and_blanks_nonfinite(tmp_path):
    settings = DummySettings(tmp_path)
    style.write_csv(settings, "sample", ["name", "value"], [
        ("South Africa, Republic", 1.25), ("missing", None), ("nan", float("nan"))
    ])
    path = tmp_path / "figures" / "manuscript" / "data" / "sample.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[1] == ["South Africa, Republic", "1.25"]
    assert rows[2] == ["missing", ""]
    assert rows[3] == ["nan", ""]
