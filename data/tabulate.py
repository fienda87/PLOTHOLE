import csv

rows = list(csv.DictReader(open("data/fill_test.csv", encoding="utf-8")))
idx = {(r["condition"], float(r["voxel"]), float(r["cell"])): r for r in rows}


def f(v, scale=1.0):
    return f"{v*scale:.1f}"


print("| voxel | cell | cov (penuh) | err_fill penuh | err_fill ½ hilang | err_fill tengah hilang | err_excl penuh | err_excl ½ hilang | err_excl tengah hilang | bias sel maks (mm) |")
print("|---|---|---|---|---|---|---|---|---|---|")
for vox in (0.002, 0.005, 0.010):
    for cell in (0.001, 0.002, 0.005, 0.010):
        a = idx[("full", vox, cell)]
        b = idx[("half_missing", vox, cell)]
        c = idx[("center_missing", vox, cell)]
        bias = max(abs(float(x["fill_cell_bias_mm"])) for x in (a, b, c))
        print(f"| {vox*1e3:.0f} mm | {cell*1e3:.0f} mm | "
              f"{float(a['coverage'])*100:.0f}% | {float(a['err_fill'])*100:+.1f}% | "
              f"{float(b['err_fill'])*100:+.1f}% | {float(c['err_fill'])*100:+.1f}% | "
              f"{float(a['err_excl'])*100:+.1f}% | {float(b['err_excl'])*100:+.1f}% | "
              f"{float(c['err_excl'])*100:+.1f}% | {bias:.1f} |")

fill = [abs(float(r["err_fill"])) for r in rows]
excl = [abs(float(r["err_excl"])) for r in rows]
print()
print(f"fill: maks |err| {max(fill)*100:.2f}% , median {sorted(fill)[len(fill)//2]*100:.2f}% , n={len(fill)}")
print(f"exclude: maks |err| {max(excl)*100:.2f}% , median {sorted(excl)[len(excl)//2]*100:.2f}%")
for cond in ("full", "half_missing", "center_missing"):
    fe = [abs(float(r["err_fill"])) for r in rows if r["condition"] == cond]
    print(f"  {cond:<14} fill maks {max(fe)*100:.2f}%")