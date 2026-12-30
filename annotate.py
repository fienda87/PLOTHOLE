"""Anotasi poligon GT RGB-only + proyeksi ke label per titik.

Alur (protokol-anotasi-v1, editor buta-depth):
1. Mode edit: gambar poligon di RGB saja (klik = titik, n = poligon baru,
   u = undo titik, ENTER = simpan, ESC = keluar tanpa simpan). Depth tidak
   ditampilkan dan tidak dipakai menggeser titik; anotator tidak melihat depth.
2. Mode proyeksi: baca poligon, rekonstruksi titik 3D dari depth_median + K,
   label titik yang jatuh di dalam poligon = pothole (1), luar = 0.
3. Hasil: labels_gt.npy (H,W uint8, 1=pothole) + labels_gt.json (metadata).

Fitur editor:
- Tampilan: RGB + isi poligon transparan dan garis tepi.
- Zoom (scroll / +-), pan (drag kanan / tombol panah), grid piksel saat zoom besar.
- Tidak ada panel depth, tidak ada snap tepi depth, tidak ada cek depth saat edit.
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


def _segments_intersect(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def validate_polygons(polygons, width: int, height: int):
    for index, polygon in enumerate(polygons, 1):
        if len(polygon) < 3:
            return f"Poligon {index} memiliki kurang dari tiga titik"
        if any(not (0 <= x < width and 0 <= y < height) for x, y in polygon):
            return f"Koordinat poligon {index} di luar citra"
        count = len(polygon)
        for first in range(count):
            a, b = polygon[first], polygon[(first + 1) % count]
            for second in range(first + 1, count):
                if second in (first, (first + 1) % count) or (second + 1) % count == first:
                    continue
                c, d = polygon[second], polygon[(second + 1) % count]
                if _segments_intersect(a, b, c, d):
                    return f"Sisi poligon {index} berpotongan sendiri"
    return None


def load_session(folder: str):
    med = np.load(os.path.join(folder, "depth_median.npy"))  # (H,W) float32 m, NaN invalid
    K = np.load(os.path.join(folder, "K.npy"))
    rgb_path = os.path.join(folder, "rgb.png")
    rgb = cv2.imread(rgb_path) if os.path.exists(rgb_path) else None
    return med, K, rgb


class PolyEditor:
    """Editor poligon RGB-only dengan zoom/pan dan isi transparan."""

    def __init__(self, folder: str, med, rgb, scene_type: str = "positive",
                 negative_confirmed: bool = False):
        if rgb is None:
            raise FileNotFoundError(os.path.join(folder, "rgb.png"))
        self.folder = folder
        self.polys: list[list[list[int]]] = []
        json_path = os.path.join(folder, "labels_gt.json")
        if os.path.exists(json_path):
            with open(json_path, encoding="utf-8") as f:
                self.polys = json.load(f).get("polygons_px", [])
        self.cur: list[list[int]] = []
        self.annotation_flag = 0
        self.review_status = "pending_review"
        self.scene_type = scene_type
        self.negative_confirmed = negative_confirmed
        self.rgb = rgb
        self.h, self.w = rgb.shape[:2]
        # --- view state ---
        self.zoom = 1.0
        self.pan = [0, 0]
        self.dragging = False
        self.last_mouse = (0, 0)
        self.msg = ("negatif terkonfirmasi; r=tinjau f=bekukan ENTER=simpan ESC=keluar"
                    if scene_type == "negative" and negative_confirmed else
                    "klik=titik n=poligon u=undo a=ambigu r=ditinjau f=bekukan ENTER=simpan ESC=keluar")
        self.win = "annotate"

    # ---------- rendering ----------
    def base_frame(self) -> np.ndarray:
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
        status = f"rgb  zoom x{self.zoom:.1f}  poligon: {len(self.polys)}  titik: {len(self.cur)}  |  {self.msg}"
        cv2.putText(out, status[:150], (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (0, 255, 0), 1, cv2.LINE_AA)
        return out

    # ---------- interaksi ----------
    def to_image_coords(self, sx: int, sy: int) -> tuple[int, int]:
        x = int((sx + self.pan[0]) / self.zoom)
        y = int((sy + self.pan[1]) / self.zoom)
        return max(0, min(self.w - 1, x)), max(0, min(self.h - 1, y))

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
            self.pan[0] = int(np.clip(self.pan[0], 0, max(0, self.w * self.zoom - self.w)))
            self.pan[1] = int(np.clip(self.pan[1], 0, max(0, self.h * self.zoom - self.h)))

    def run(self):
        cv2.namedWindow(self.win, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(self.win, self.on_mouse)
        while True:
            cv2.imshow(self.win, self.draw_view())
            key = cv2.waitKey(30) & 0xFF
            if key == ord('n') and len(self.cur) >= 3:
                self.polys.append(self.cur)
                self.cur = []
            elif key == ord('u'):
                if self.cur:
                    self.cur.pop()
                elif self.polys:
                    self.polys.pop()
            elif key == ord('a'):
                self.annotation_flag = 1 - self.annotation_flag
                self.msg = f"annotation_flag={self.annotation_flag}"
            elif key == ord('r'):
                self.review_status = "reviewed"
                self.msg = "status peninjauan: reviewed"
            elif key == ord('f'):
                if self.review_status == "reviewed" and not self.annotation_flag:
                    self.review_status = "frozen"
                    self.msg = "label dibekukan"
                else:
                    self.msg = "Tinjau label dan selesaikan annotation_flag sebelum membekukan"
            elif key in (ord('+'), ord('=')):
                self.zoom = float(np.clip(self.zoom * 1.2, 1.0, 16.0))
            elif key == ord('-'):
                self.zoom = float(np.clip(self.zoom / 1.2, 1.0, 16.0))
            elif key in (13, 10):
                if len(self.cur) >= 3:
                    self.polys.append(self.cur)
                    self.cur = []
                if self.save():
                    break
            elif key == 27:
                print("batal, tidak disimpan")
                break
        cv2.destroyAllWindows()

    def save(self):
        if self.scene_type == "negative":
            if not self.negative_confirmed:
                self.msg = "Konfirmasi manual negatif wajib"
                return False
            if self.polys or self.cur:
                self.msg = "Anotasi negatif tidak memakai poligon"
                return False
        else:
            error = validate_polygons(self.polys, self.w, self.h)
            if error:
                self.msg = error
                return False
            if not self.polys:
                self.msg = "Masker kosong positif tidak valid"
                return False
        meta = {
            "session": os.path.basename(self.folder),
            "protocol": PROTOCOL,
            "annotator": "Risky Alfienda",
            "date": date.today().isoformat(),
            "polygons_px": self.polys,
            "annotation_flag": self.annotation_flag,
            "review_status": "needs_review" if self.annotation_flag else self.review_status,
            "scene_type": self.scene_type,
            "negative_confirmed": self.negative_confirmed,
            "label_version": "rgb-polygon-v2",
            "rgb_to_depth": {"type": "identity", "rgb_shape": [self.h, self.w],
                             "depth_shape": [self.h, self.w]},
            "notes": "",
        }
        with open(os.path.join(self.folder, "labels_gt.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        if self.scene_type == "negative":
            med = np.load(os.path.join(self.folder, "depth_median.npy"), mmap_mode="r")
            np.save(os.path.join(self.folder, "labels_gt.npy"), np.zeros(med.shape, dtype=np.uint8))
        else:
            project_labels(self.folder)
        meta_path = os.path.join(self.folder, "meta.json")
        if os.path.exists(meta_path):
            with open(meta_path, encoding="utf-8") as f:
                session_meta = json.load(f)
            session_meta.update(label_version=meta["label_version"],
                                annotation_flag=str(self.annotation_flag),
                                review_status=meta["review_status"],
                                negative_confirmed=self.negative_confirmed)
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(session_meta, f, indent=2)
        print("poligon tersimpan:", len(self.polys))
        return True


def project_labels(folder: str):
    """Titik 3D dari depth_median + K; label 1 jika pikselnya di dalam poligon."""
    med, K, rgb = load_session(folder)
    json_path = os.path.join(folder, "labels_gt.json")
    with open(json_path, encoding="utf-8") as f:
        meta = json.load(f)
    h, w = med.shape
    if rgb is not None and rgb.shape[:2] != (h, w):
        raise ValueError(f"Kisi RGB {rgb.shape[1]}x{rgb.shape[0]} tidak sama dengan depth {w}x{h}")
    mask = np.zeros((h, w), np.uint8)
    if meta.get("scene_type") == "negative":
        if not meta.get("negative_confirmed"):
            raise ValueError("Konfirmasi manual adegan negatif belum ada")
        np.save(os.path.join(folder, "labels_gt.npy"), mask)
        print("masker negatif terkonfirmasi tersimpan")
        return
    for poly in meta["polygons_px"]:
        error = validate_polygons([poly], w, h)
        if error:
            raise ValueError(error)
        cv2.fillPoly(mask, [np.array(poly, np.int32)], 1)
    if not mask.any():
        raise ValueError("Masker kosong; anotasi negatif perlu konfirmasi manual")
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
        if os.path.exists(os.path.join(folder, "labels_gt.json")):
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
            scene_type = sys.argv[3] if len(sys.argv) >= 4 else "positive"
            negative_confirmed = len(sys.argv) >= 5 and sys.argv[4] == "--negative-confirmed"
            PolyEditor(folder, med, rgb, scene_type, negative_confirmed).run()
        elif mode == "apply":
            project_labels(folder)
        elif mode == "batch":
            batch_annotate(folder)
        else:
            print(__doc__)
    else:
        print(__doc__)
