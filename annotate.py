"""Anotasi poligon GT di depth_median + proyeksi ke label per titik.

Alur (protokol-anotasi-v1):
1. Mode edit: gambar poligon di jendela (klik = titik, n = baru, u = undo titik,
   ENTER = simpan, ESC = keluar tanpa simpan). Menampilkan RGB dan depth median.
2. Mode proyeksi: baca poligon, rekonstruksi titik 3D dari depth_median + K,
   label titik yang jatuh di dalam poligon = pothole (1), luar = 0.
3. Hasil: labels_gt.npy (H,W uint8, 1=pothole) + labels_gt.json (metadata).

Fitur editor:
- Tampilan: RGB, depth (skala abu), depth+poligon, RGB+poligon (tombol 1-4 / klik).
- Zoom (scroll / +-), pan (drag kanan / tombol panah), grid piksel saat zoom besar.
- Snap ke tepi depth (gradient Sobel) saat menekan s = titik berikut tertarik
  ke tepi terdekat, membatasi poligon di bibir patah.
- Isi poligon transparan supaya terlihat apa yang sudah tercakup.
- Cek otomatis saat simpan: median depth dalam vs luar; peringatan bila dalam
  tidak lebih dalam (lubang terisi material / poligon salah).
- Notasi tersimpan tiap kali ENTER; ESC keluar tanpa merusak yang tersimpan.

Pemakaian:
    python annotate.py edit  data/lubang01_0p70m_123456
    python annotate.py apply data/lubang01_0p70m_123456
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date

import cv2
import numpy as np

PROTOCOL = "protokol-anotasi-v1"


def load_session(folder: str):
    med = np.load(os.path.join(folder, "depth_median.npy"))  # (H,W) float32 m, NaN invalid
    K = np.load(os.path.join(folder, "K.npy"))
    rgb_path = os.path.join(folder, "rgb.png")
    rgb = cv2.imread(rgb_path) if os.path.exists(rgb_path) else None
    return med, K, rgb


def depth_to_u8(med: np.ndarray) -> np.ndarray:
    z = med.copy()
    lo, hi = np.nanpercentile(z, 2), np.nanpercentile(z, 98)
    z = np.clip((z - lo) / max(hi - lo, 1e-6), 0, 1)
    z = np.nan_to_num(z, nan=0.0)
    return (z * 255).astype(np.uint8)


class PolyEditor:
    """Editor poligon dengan zoom/pan, snap tepi, isi transparan, cek depth."""

    MODES = ("rgb", "depth", "depth+poly", "rgb+poly")

    def __init__(self, folder: str, med, rgb):
        self.folder = folder
        self.med = med
        self.polys: list[list[list[int]]] = []
        json_path = os.path.join(folder, "labels_gt.json")
        if os.path.exists(json_path):
            with open(json_path, encoding="utf-8") as f:
                self.polys = json.load(f).get("polygons_px", [])
        self.cur: list[list[int]] = []
        # --- layer gambar ---
        self.depth_u8 = depth_to_u8(med)
        self.depth_bgr = cv2.cvtColor(self.depth_u8, cv2.COLOR_GRAY2BGR)
        self.rgb = rgb if rgb is not None else np.zeros_like(self.depth_bgr)
        # --- tepi depth untuk snap (gradient Sobel atas NaN-fill median blur) ---
        self.edges = self._edge_map()
        # --- view state ---
        self.mode = 3  # rgb+poly default
        self.zoom = 1.0
        self.pan = [0, 0]
        self.dragging = False
        self.last_mouse = (0, 0)
        self.msg = "klik=titik s=snap n=poligon u=undo 1-4=lapisan +/-=zoom ENTER=simpan ESC=keluar"
        self.win = "annotate"

    # ---------- gambar bantu ----------
    def _edge_map(self) -> np.ndarray:
        z = np.nan_to_num(self.med, nan=float(np.nanmedian(self.med)))
        z8 = cv2.normalize(z, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        gx = cv2.Sobel(z8, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(z8, cv2.CV_32F, 0, 1, ksize=3)
        mag = cv2.magnitude(gx, gy)
        mag = cv2.normalize(mag, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, edge = cv2.threshold(mag, 40, 255, cv2.THRESH_BINARY)
        return edge

    def snap_point(self, x: int, y: int, radius: int = 12) -> tuple[int, int]:
        """Cari piksel tepi terdekat dalam radius; kalau tidak ada, titik asli."""
        h, w = self.edges.shape
        x0, x1 = max(0, x - radius), min(w, x + radius + 1)
        y0, y1 = max(0, y - radius), min(h, y + radius + 1)
        patch = self.edges[y0:y1, x0:x1]
        ys, xs = np.nonzero(patch)
        if len(xs) == 0:
            return x, y
        d2 = (ys + y0 - y) ** 2 + (xs + x0 - x) ** 2
        i = int(np.argmin(d2))
        return int(xs[i] + x0), int(ys[i] + y0)

    def check_depth(self) -> str:
        """Median depth dalam vs luar; peringatan bila dalam tidak lebih dalam."""
        mask = np.zeros(self.med.shape, np.uint8)
        for poly in self.polys:
            cv2.fillPoly(mask, [np.array(poly, np.int32)], 1)
        inside, outside = self.med[mask == 1], self.med[mask == 0]
        if not np.isfinite(inside).any() or not np.isfinite(outside).any():
            return "kedalaman tidak tersedia"
        d_in = float(np.nanmedian(inside)) * 1000
        d_out = float(np.nanmedian(outside)) * 1000
        diff = d_in - d_out
        if diff <= 0:
            return f"PERINGATAN: dalam {d_in:.0f} mm >= luar {d_out:.0f} mm (lubang terisi/ambigu)"
        return f"selisih depth: {diff:.0f} mm (dalam lebih dalam, OK)"

    # ---------- rendering ----------
    def base_frame(self) -> np.ndarray:
        name = self.MODES[self.mode]
        if name == "rgb":
            return self.rgb.copy()
        if name == "depth":
            return self.depth_bgr.copy()
        if name == "depth+poly":
            return self.overlay(self.depth_bgr)
        return self.overlay(self.rgb)

    def overlay(self, base: np.ndarray) -> np.ndarray:
        out = base.copy()
        fill = np.zeros_like(out)
        for poly in self.polys + [self.cur]:
            if len(poly) >= 3:
                cv2.fillPoly(fill, [np.array(poly, np.int32)], (0, 0, 180))
        cv2.addWeighted(fill, 0.35, out, 1.0, 0, out)
        for poly in self.polys + [self.cur]:
            if len(poly) >= 2:
                cv2.polylines(out, [np.array(poly, np.int32)], True, (0, 0, 255), 2)
        return out

    def draw_view(self) -> np.ndarray:
        base = self.base_frame()
        h, w = base.shape[:2]
        if self.zoom != 1.0:
            zsw, zsh = int(w * self.zoom), int(h * self.zoom)
            base = cv2.resize(base, (zsw, zsh), interpolation=cv2.INTER_NEAREST)
            base = base[self.pan[1]:self.pan[1] + h, self.pan[0]:self.pan[0] + w]
            self._pad = base
            if base.shape[0] < h or base.shape[1] < w:
                canvas = np.zeros((h, w, 3), np.uint8)
                canvas[:base.shape[0], :base.shape[1]] = base
                base = canvas
        out = base.copy()
        if self.zoom > 4.0:  # grid piksel saat zoom besar
            step = max(1, int(self.zoom))
            for gx in range(0, w, step):
                cv2.line(out, (gx * step - self.pan[0], 0),
                         (gx * step - self.pan[0], h), (60, 60, 60), 1)
            for gy in range(0, h, step):
                cv2.line(out, (0, gy * step - self.pan[1]),
                         (w, gy * step - self.pan[1]), (60, 60, 60), 1)
        status = f"{self.MODES[self.mode]}  zoom x{self.zoom:.1f}  poligon: {len(self.polys)}  titik: {len(self.cur)}  |  {self.check_depth()}"
        cv2.putText(out, status[:150], (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (0, 255, 0), 1, cv2.LINE_AA)
        return out

    # ---------- interaksi ----------
    def to_image_coords(self, sx: int, sy: int) -> tuple[int, int]:
        x = int((sx + self.pan[0]) / self.zoom)
        y = int((sy + self.pan[1]) / self.zoom)
        h, w = self.med.shape
        return max(0, min(w - 1, x)), max(0, min(h - 1, y))

    def on_mouse(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            ix, iy = self.to_image_coords(x, y)
            self.cur.append([ix, iy])
        elif event == cv2.EVENT_RBUTTONDOWN:
            self.dragging = True
            self.last_mouse = (x, y)
        elif event == cv2.EVENT_MOUSEMOVE and self.dragging:
            self.pan[0] = max(0, self.pan[0] - (x - self.last_mouse[0]))
            self.pan[1] = max(0, self.pan[1] - (y - self.last_mouse[1]))
            self.last_mouse = (x, y)
        elif event == cv2.EVENT_RBUTTONUP:
            self.dragging = False
        elif event == cv2.EVENT_MOUSEWHEEL:
            self.zoom = float(np.clip(self.zoom * (1.2 if flags > 0 else 1 / 1.2), 1.0, 16.0))
            h, w = self.med.shape
            self.pan[0] = int(np.clip(self.pan[0], 0, max(0, w * self.zoom - w)))
            self.pan[1] = int(np.clip(self.pan[1], 0, max(0, h * self.zoom - h)))

    def run(self):
        cv2.namedWindow(self.win, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(self.win, self.on_mouse)
        while True:
            cv2.imshow(self.win, self.draw_view())
            key = cv2.waitKey(30) & 0xFF
            if key == ord('n') and len(self.cur) >= 3:
                self.polys.append(self.cur)
                self.cur = []
            elif key == ord('s') and self.cur:
                sx, sy = self.snap_point(*self.cur[-1])
                self.cur[-1] = [sx, sy]
            elif key == ord('u'):
                if self.cur:
                    self.cur.pop()
                elif self.polys:
                    self.polys.pop()
            elif ord('1') <= key <= ord('4'):
                self.mode = key - ord('1')
            elif key in (ord('+'), ord('=')):
                self.zoom = float(np.clip(self.zoom * 1.2, 1.0, 16.0))
            elif key == ord('-'):
                self.zoom = float(np.clip(self.zoom / 1.2, 1.0, 16.0))
            elif key in (13, 10):
                if len(self.cur) >= 3:
                    self.polys.append(self.cur)
                    self.cur = []
                self.save()
                break
            elif key == 27:
                print("batal, tidak disimpan")
                break
        cv2.destroyAllWindows()

    def save(self):
        meta = {
            "session": os.path.basename(self.folder),
            "protocol": PROTOCOL,
            "annotator": "Risky Alfienda",
            "date": date.today().isoformat(),
            "polygons_px": self.polys,
            "notes": "",
        }
        with open(os.path.join(self.folder, "labels_gt.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        print("poligon tersimpan:", len(self.polys))
        print(self.check_depth())


def project_labels(folder: str):
    """Titik 3D dari depth_median + K; label 1 jika pikselnya di dalam poligon."""
    med, K, _ = load_session(folder)
    json_path = os.path.join(folder, "labels_gt.json")
    with open(json_path, encoding="utf-8") as f:
        meta = json.load(f)
    h, w = med.shape
    mask = np.zeros((h, w), np.uint8)
    for poly in meta["polygons_px"]:
        cv2.fillPoly(mask, [np.array(poly, np.int32)], 1)
    labels = np.where(mask > 0, 1, 0).astype(np.uint8)
    np.save(os.path.join(folder, "labels_gt.npy"), labels)
    inside = labels == 1
    n_in = int(np.isfinite(med[inside]).sum())
    depth_in = med[inside]
    depth_out = med[labels == 0]
    print(f"piksel pothole: {int(inside.sum())}, titik valid di dalam: {n_in}")
    if n_in:
        print(f"median depth dalam: {np.nanmedian(depth_in) * 1000:.0f} mm, "
              f"luar: {np.nanmedian(depth_out) * 1000:.0f} mm, "
              f"selisih: {(np.nanmedian(depth_out) - np.nanmedian(depth_in)) * 1000:.0f} mm")
    print("labels_gt.npy tersimpan")


def batch_annotate(pattern: str):
    """Anotasi banyak sesi berurutan dalam satu jalan program.

    Sesi diurutkan dari glob pattern (mis. 'data/lubang*'). Progres disimpan di
    data/_batch_annotasi.json: sesi yang sudah punya labels_gt.json dilewati,
    ESC = pause (lanjut nanti), ENTER = simpan + otomatis lanjut sesi berikutnya.
    """
    import glob as _glob
    folders = sorted(f for f in _glob.glob(pattern) if os.path.isdir(f))
    if not folders:
        print("tidak ada folder untuk pattern:", pattern)
        return
    todo = [f for f in folders if not os.path.exists(os.path.join(f, "labels_gt.json"))]
    done = [os.path.basename(f) for f in folders if f not in todo]
    print(f"total {len(folders)} sesi | sudah dianotasi {len(done)} | tersisa {len(todo)}")
    if not todo:
        print("semua sudah dianotasi. jalankan 'apply' per sesi untuk membuat labels_gt.npy")
        return
    idx_path = os.path.join("data", "_batch_annotasi.json")
    for i, folder in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] {os.path.basename(folder)}")
        med, _, rgb = load_session(folder)
        ed = PolyEditor(folder, med, rgb)
        ed.win = f"batch {i}/{len(todo)} - {os.path.basename(folder)}"
        ed.run()  # ENTER = simpan lalu lanjut; ESC = batal sesi ini saja
        project_labels(folder)
        if os.path.exists(os.path.join(folder, "labels_gt.npy")):
            done.append(os.path.basename(folder))
            with open(idx_path, "w", encoding="utf-8") as f:
                json.dump({"protocol": PROTOCOL, "annotated": done}, f, indent=2)
        else:
            print("dilewati (batal), jalankan ulang untuk melanjutkan")
    print(f"selesai. dianotasi {len(done)}/{len(folders)}. index: {idx_path}")


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        mode, folder = sys.argv[1], sys.argv[2]
        if mode == "edit":
            med, _, rgb = load_session(folder)
            PolyEditor(folder, med, rgb).run()
        elif mode == "apply":
            project_labels(folder)
        elif mode == "batch":
            batch_annotate(folder)
        else:
            print(__doc__)
    else:
        print(__doc__)
