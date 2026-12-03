"""Gambar E3 (sintetis) dari data/sweep_*.csv + data/fill_test.csv.

Metrik master: error volume relatif terhadap ground truth analitik (err_vs_gt).
Output: figures/*.png (300 DPI) + figures/captions.json.

Jalankan: python figures.py
"""

import csv
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "figures")

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 8,
    "axes.titlesize": 9,
    "axes.titleweight": "bold",
    "axes.labelsize": 8,
    "axes.linewidth": 0.6,
    "legend.fontsize": 7,
    "legend.edgecolor": "#cccccc",
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.08,
    "grid.alpha": 0.15,
    "grid.linewidth": 0.5,
    "lines.linewidth": 1.3,
})
BLUE, RED, GREEN, ORANGE, GRAY = "#2060cc", "#cc3030", "#208040", "#cc7020", "#666666"


def read_csv(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def col(rows, key, scale=1.0):
    return np.array([float(r[key]) * scale for r in rows])


def style(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, which="major")


def fig_volume_error():
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.0))
    for ax, name, label in (
        (axes[0], "sweep_voxel.csv", "Ukuran voxel (mm)"),
        (axes[1], "sweep_cell.csv", "Ukuran sel grid (mm)"),
    ):
        rows = read_csv(name)
        x = col(rows, "value", 1e3)
        y = col(rows, "err_vs_gt", 100.0)
        ax.plot(x, y, "o-", color=BLUE)
        for xi, yi in zip(x, y):
            ax.annotate(f"{yi:.2f}", (xi, yi), textcoords="offset points",
                        xytext=(0, 6), ha="center", fontsize=6, color=GRAY)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{v:g}" for v in x])
        ax.minorticks_off()
        ax.set_xlabel(label)
        ax.set_ylim(0, max(4.0, float(np.nanmax(y)) * 1.3))
        style(ax)
    axes[0].set_ylabel("Error volume vs GT analitik (%)")
    axes[0].set_title("(a) Voxel downsampling")
    axes[1].set_title("(b) Resolusi grid")
    fig.tight_layout()
    path = os.path.join(OUT, "fig_e3_volume_error.png")
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_coverage():
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.0))
    for ax, name, label in (
        (axes[0], "sweep_voxel.csv", "Ukuran voxel (mm)"),
        (axes[1], "sweep_cell.csv", "Ukuran sel grid (mm)"),
    ):
        rows = read_csv(name)
        x = col(rows, "value", 1e3)
        y = col(rows, "coverage", 100.0)
        ax.plot(x, y, "s-", color=ORANGE, markersize=4)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{v:g}" for v in x])
        ax.minorticks_off()
        ax.set_ylim(0, 105)
        ax.set_xlabel(label)
        ax.set_ylabel("Coverage sel berdata (%)")
        style(ax)
    axes[0].set_title("(a) Voxel downsampling")
    axes[1].set_title("(b) Resolusi grid")
    fig.tight_layout()
    path = os.path.join(OUT, "fig_e3_coverage.png")
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_fill_rule():
    rows = read_csv("fill_test.csv")
    ef = np.abs(col(rows, "err_fill", 100.0))
    ee = np.abs(col(rows, "err_excl", 100.0))
    cell = col(rows, "cell", 1e3)

    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.0))
    ax = axes[0]
    ax.scatter(ee, ef, s=14, color=BLUE, alpha=0.8, edgecolor="white", linewidth=0.3)
    lim = (0.2, 150)
    ax.plot(lim, lim, "--", color=GRAY, linewidth=0.8, label="1:1")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(*lim)
    ax.set_ylim(*lim)
    ax.set_xlabel("|error| R1 tanpa isi (%)")
    ax.set_ylabel("|error| R2 nearest fill (%)")
    ax.legend(loc="upper left")
    ax.set_title("(a) Per run (36 kombinasi)")
    style(ax)

    ax = axes[1]
    cells = sorted(set(cell.tolist()))
    mf = [float(np.nanmax(ef[cell == c])) for c in cells]
    me = [float(np.nanmax(ee[cell == c])) for c in cells]
    idx = np.arange(len(cells))
    w = 0.36
    ax.bar(idx - w / 2, me, w, color=RED, label="R1 tanpa isi", edgecolor="white", linewidth=0.4)
    ax.bar(idx + w / 2, mf, w, color=GREEN, label="R2 nearest fill", edgecolor="white", linewidth=0.4)
    for i, v in enumerate(mf):
        ax.annotate(f"{v:.1f}", (i + w / 2, v), textcoords="offset points",
                    xytext=(0, 3), ha="center", fontsize=6, color=GREEN)
    ax.set_xticks(idx)
    ax.set_xticklabels([f"{c:g}" for c in cells])
    ax.set_xlabel("Ukuran sel grid (mm)")
    ax.set_ylabel("|error| volume maksimum (%)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False)
    ax.set_title("(b) Nilai terburuk per resolusi")
    style(ax)
    fig.tight_layout()
    path = os.path.join(OUT, "fig_e3_fill_rule.png")
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_pipeline():
    fig, ax = plt.subplots(figsize=(7.0, 3.94))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")

    PALETTE = {"input": "#cfe2f3", "agent": "#9fc5e8",
               "output": "#b6d7a8", "control": "#ead1dc",
               "border": "#2060cc"}

    def box(x, y, w, h, text, color):
        bb = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.12",
                            ec=PALETTE["border"], fc=color, lw=0.8)
        ax.add_patch(bb)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=7, fontweight="bold", color="#1a1a1a")

    def arrow(x1, y1, x2, y2, rad=0.0):
        a = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="->",
                            mutation_scale=9, color=PALETTE["border"], lw=0.8,
                            connectionstyle=f"arc3,rad={rad}")
        ax.add_patch(a)

    labels = [
        "1. Akuisisi\ndepth map",
        "2. Point cloud\n(deproyeksi K)",
        "3. Pra-pemrosesan\n(SOR + voxel)",
        "4. Bidang referensi\n(RANSAC 2 pass)",
        "5. Raster + ROI\n(threshold t_hole)",
        "6. Sel kosong\n(R1 / R2)",
        "7. Dimensi\n(OBB 2D)",
        "8. Volume\n(grid integration)",
        "9. Evaluasi\nakurasi",
        "10. Sensitivitas\n(OFAT)",
    ]
    colors = [PALETTE["input"]] * 5 + [PALETTE["agent"]] * 3 + [PALETTE["output"]] + [PALETTE["control"]]
    xs = [0.2, 2.1, 4.0, 5.9, 7.8]
    top_y, bot_y, w, h = 4.2, 1.6, 1.7, 0.85
    for i, lab in enumerate(labels[:5]):
        box(xs[i], top_y, w, h, lab, colors[i])
    for i, lab in enumerate(labels[5:]):
        box(xs[i], bot_y, w, h, lab, colors[5 + i])

    for i in range(4):
        arrow(xs[i] + w, top_y + h / 2, xs[i + 1], top_y + h / 2)
    for i in range(4):
        arrow(xs[i] + w, bot_y + h / 2, xs[i + 1], bot_y + h / 2)
    # connector row1 -> row2 (kanan ke kiri, bawah)
    ax.plot([xs[4] + w / 2, xs[4] + w / 2], [top_y, 3.1], color=PALETTE["border"], lw=0.8)
    ax.plot([xs[4] + w / 2, xs[0] + w / 2], [3.1, 3.1], color=PALETTE["border"], lw=0.8)
    arrow(xs[0] + w / 2, 3.1, xs[0] + w / 2, bot_y + h, rad=0.0)

    ax.text(5.0, 5.6, "Pipeline estimasi dimensi & volume lubang jalan (OAK-D Lite)",
            ha="center", va="center", fontsize=9, fontweight="bold", color="#1a1a1a")
    fig.tight_layout()
    path = os.path.join(OUT, "fig_pipeline.png")
    fig.savefig(path)
    plt.close(fig)
    return path


CAPTIONS = {
    "fig_pipeline": (
        "Alur pipeline estimasi dimensi dan volume lubang jalan dari akuisisi depth map "
        "OAK-D Lite hingga analisis sensitivitas parameter. Setiap langkah dicatat sebagai "
        "diagnostik (valid_ratio, plane_rms, contamin, coverage) untuk audit hasil."
    ),
    "fig_e3_volume_error": (
        "Error volume relatif terhadap ground truth analitik pada geometri sintetis, "
        "untuk variasi ukuran voxel (a) dan resolusi grid (b). Kedua panel memakai "
        "metrik master yang sama sehingga dapat dibandingkan langsung."
    ),
    "fig_e3_coverage": (
        "Coverage sel raster yang memiliki data pada geometri sintetis, untuk variasi "
        "ukuran voxel (a) dan resolusi grid (b). Coverage menurun tajam ketika ukuran "
        "sel lebih kecil daripada jarak antar titik, sehingga nilai-nilai tersebut "
        "bertumpu pada ekstrapolasi pengisian sel kosong."
    ),
    "fig_e3_fill_rule": (
        "Perbandingan aturan penanganan sel kosong pada 36 kombinasi parameter: "
        "R1 tanpa pengisian versus R2 nearest fill. Panel (a) memperlihatkan setiap run "
        "terhadap garis 1:1; panel (b) memperlihatkan nilai error terburuk per resolusi grid."
    ),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    paths = [fig_pipeline(), fig_volume_error(), fig_coverage(), fig_fill_rule()]
    with open(os.path.join(OUT, "captions.json"), "w", encoding="utf-8") as f:
        json.dump(CAPTIONS, f, ensure_ascii=False, indent=1)
    for p in paths:
        print("tulis", os.path.relpath(p, HERE))
    print("tulis figures/captions.json")


if __name__ == "__main__":
    main()
