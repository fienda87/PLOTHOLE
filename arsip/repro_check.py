"""Cek reproduksibilitas satu baris tabel lama terhadap kode sekarang."""
from __future__ import annotations

import csv
import os
import sys

# Skrip ini di arsip/ tetapi mengimpor fill_test (sesama arsip) dan pothole (root).
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.dirname(_HERE)]

import fill_test


def main():
    rows = list(csv.DictReader(open("data/fill_test.csv", encoding="utf-8")))
    old = [r for r in rows if float(r["voxel"]) == 0.002 and float(r["cell"]) == 0.002
           and r["condition"] == "full"][0]
    new = fill_test.run(0.002, 0.002, None)
    keys = ("err_fill", "err_excl", "err_lin", "coverage", "roi_cells")
    print(f"{'kunci':<12}{'lama':>12}{'baru':>12}{'sama':>7}")
    for k in keys:
        a, b = float(old[k]), float(new[k])
        print(f"{k:<12}{a:>12.6f}{b:>12.6f}{str(abs(a - b) < 1e-9):>7}")


if __name__ == "__main__":
    main()
