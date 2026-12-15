"""Regresi hash untuk SEMUA baris tabel fill_test, bukan satu baris.

Menjalankan ulang 36 kombinasi dan membandingkan setiap field numerik.
Catatan: RANSAC di fill_test memakai rng seed 0 tetap, jadi uji ini hanya
membuktikan determinisme kode, bukan variasi RANSAC.
Output: data/repro_all.json
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys

# Skrip ini di arsip/ tetapi mengimpor fill_test (sesama arsip) dan pothole (root).
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.dirname(_HERE)]

import numpy as np

import fill_test

MISS = {
    "full": None,
    "half_missing": lambda p: p[:, 0] < 0,
    "center_missing": lambda p: np.hypot(p[:, 0], p[:, 1]) < 0.02,
}
NUM = ("coverage", "coverage_lin", "v_true_raster", "v_fill", "v_excl", "v_lin",
       "err_fill", "err_excl", "err_lin", "fill_cell_bias_mm", "lin_cell_bias_mm",
       "roi_cells")


def digest(rows, keys):
    blob = "\n".join(",".join(f"{r[k]:.12g}" for k in keys) for r in rows)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def main():
    old = list(csv.DictReader(open("data/fill_test.csv", encoding="utf-8")))
    old_num = [{k: float(r[k]) for k in NUM} for r in old]
    new_num, diffs = [], []
    for r in old:
        got = fill_test.run(float(r["cell"]), float(r["voxel"]), MISS[r["condition"]])
        rec = {k: float(got[k]) for k in NUM}
        new_num.append(rec)
        for k in NUM:
            if abs(rec[k] - float(r[k])) > 1e-9:
                diffs.append(dict(condition=r["condition"], voxel=r["voxel"],
                                  cell=r["cell"], field=k,
                                  old=float(r[k]), new=rec[k]))
    h_old, h_new = digest(old_num, NUM), digest(new_num, NUM)
    out = dict(rows=len(old), mismatched_fields=len(diffs), hash_old=h_old,
               hash_new=h_new, identical=h_old == h_new, diffs=diffs[:20])
    print(f"baris={out['rows']}  field beda={out['mismatched_fields']}  "
          f"hash {h_old} vs {h_new}  identik={out['identical']}")
    json.dump(out, open("data/repro_all.json", "w", encoding="utf-8"), indent=1)
    print("-> data/repro_all.json")


if __name__ == "__main__":
    main()
