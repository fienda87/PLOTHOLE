"""Kutip ulang angka dari run lama pada konfigurasi B0 + interval bootstrap median.

Tidak menjalankan simulasi baru: hanya membaca data/*.json dan data/fill_test.csv.
Output: data/b0_summary.json
"""
from __future__ import annotations

import csv
import json

import numpy as np


def boot_median_ci(x, n=4000, seed=0):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    med = np.array([np.median(rng.choice(x, len(x), replace=True)) for _ in range(n)])
    return float(np.percentile(med, 2.5)), float(np.percentile(med, 97.5))


def main():
    out = {"fill_B0": [], "diag_bootstrap": []}

    with open("data/fill_test.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if float(r["voxel"]) == 0.002 and float(r["cell"]) == 0.002:
            rec = {k: (float(v) if k not in ("condition",) else v) for k, v in r.items()}
            out["fill_B0"].append(rec)
    print("== R1/R2/R3 pada B0 (voxel 2, cell 2) ==")
    for r in out["fill_B0"]:
        print(f"{r['condition']:<15}cov={r['coverage']*100:>3.0f}%  "
              f"R2={r['err_fill']*100:>7.2f}%  R1={r['err_excl']*100:>8.2f}%  "
              f"R3={r['err_lin']*100:>7.2f}%")
    for tag, name in (("err_fill", "R2"), ("err_excl", "R1"), ("err_lin", "R3")):
        v = np.array([abs(r[tag]) for r in out["fill_B0"]])
        print(f"  {name}: maks {v.max()*100:.2f}%  median {np.median(v)*100:.2f}%")

    d = json.load(open("data/diag_shallow.json", encoding="utf-8"))
    print("\n== bootstrap median (4000 resample) atas 30 seed ==")
    print(f"{'h':>4}{'sig':>5}{'median':>9}{'CI95 median':>20}{'gagal':>7}")
    for c in d["cells"]:
        lo, hi = boot_median_ci(c["errs"])
        out["diag_bootstrap"].append(dict(h_mm=c["h_mm"], noise_mm=c["noise_mm"],
                                          median=c["median"], lo=lo, hi=hi,
                                          fail_rate=c["fail_rate"], n=c["n"]))
        print(f"{c['h_mm']:>4}{c['noise_mm']:>5}{c['median']*100:>8.1f}%"
              f"{lo*100:>9.1f}…{hi*100:<8.1f}{c['fail_rate']*100:>6.0f}%")

    json.dump(out, open("data/b0_summary.json", "w", encoding="utf-8"), indent=1)
    print("\n-> data/b0_summary.json")


if __name__ == "__main__":
    main()
