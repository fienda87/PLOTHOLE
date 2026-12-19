"""UI akuisisi OAK-D Lite: preview RGB/depth/3D + rekam + metrik.

Menjalankan kamera lewat pipeline capture.py (config dibekukan). Satu proses
memegang device; tutup depthai-viewer sebelum run.
Jalankan: python app.py
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import cv2
import numpy as np

import depthai as dai
from PySide6 import QtCore, QtGui, QtWidgets
import pyqtgraph as pg
import pyqtgraph.opengl as gl

from capture import DEFAULT_CONFIG, RGB, build_pipeline, load_config
from pothole import fit_plane_ransac, pointcloud_from_depth

PIXELS = [1, 2, 4, 8, 16, 32]


def sigma_rows(frames_uint16: np.ndarray, fx: float) -> list[tuple[int, float, float, float]]:
    # frames (N,H,W) uint16 mm, 0=invalid
    mm = frames_uint16.astype(np.float32)
    mm[mm == 0] = np.nan
    z = float(np.nanmedian(mm)) / 1000.0
    N, H, W = mm.shape
    rows = []
    for p in PIXELS:
        bh, bw = H // p, W // p
        crop = mm[:, : bh * p, : bw * p]
        blocks = crop.reshape(N, bh, p, bw, p).transpose(0, 1, 3, 2, 4).reshape(N, bh, bw, p * p)
        cell_mean = np.nanmean(blocks, axis=-1)
        sigma = float(np.nanmedian(np.nanstd(cell_mean, axis=0)))
        cell_mm = p * z / fx * 1000.0
        rows.append((p, cell_mm, sigma, z * 1000.0))
    return rows


def save_capture(out: str, frames: list[np.ndarray], rgb, K: np.ndarray, cfg: dict,
                 distance: float | None, note: str) -> dict:
    os.makedirs(out, exist_ok=True)
    stack = np.stack(frames)
    mm = stack.astype(np.float32)
    mm[mm == 0] = np.nan
    med = np.nanmedian(mm, axis=0)
    std = np.nanstd(mm, axis=0)
    np.save(os.path.join(out, "depth_frames.npy"), stack)
    np.save(os.path.join(out, "depth_median.npy"), med / 1000.0)
    np.save(os.path.join(out, "depth_std.npy"), std)
    np.save(os.path.join(out, "K.npy"), np.array(K))
    if rgb is not None:
        cv2.imwrite(os.path.join(out, "rgb.png"), rgb)
    with open(os.path.join(out, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True, timeout=5,
                                cwd=os.path.dirname(__file__) or ".").stdout.strip()
    except Exception:
        commit = ""
    meta = dict(device="OAK-D Lite", frames=len(frames), fps=cfg["fps"],
                distance_m=distance, note=note, config=DEFAULT_CONFIG,
                socket=str(RGB), size=cfg["rgb_size"],
                fx=float(K[0][0]), fy=float(K[1][1]),
                cx=float(K[0][2]), cy=float(K[1][2]),
                valid_ratio=float(np.isfinite(med).mean()),
                depth_median_mm=float(np.nanmedian(med)),
                std_median_mm=float(np.nanmedian(std)),
                git_commit=commit, timestamp=datetime.now().isoformat(timespec="seconds"))
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    pts = pointcloud_from_depth(med / 1000.0, meta["fx"], meta["fy"], meta["cx"], meta["cy"])
    if len(pts) > 100:
        write_ply(os.path.join(out, "cloud.ply"), pts)
    return meta


def write_ply(path: str, pts: np.ndarray) -> None:
    """PLY biner float32 x y z tanpa open3d (hemat ~4 s impor tiap rekam)."""
    pts = np.asarray(pts, "<f4")
    hdr = ("ply\nformat binary_little_endian 1.0\n"
           f"element vertex {len(pts)}\n"
           "property float x\nproperty float y\nproperty float z\n"
           "end_header\n").encode("ascii")
    with open(path, "wb") as f:
        f.write(hdr)
        f.write(pts.tobytes())


class Worker(QtCore.QThread):
    frame = QtCore.Signal(object, object, object)   # rgb_bgr, depth_mm(float32 nan), K
    status = QtCore.Signal(str)
    recorded = QtCore.Signal(str, object, object)    # folder, meta, sigma_rows
    progress = QtCore.Signal(int, int)              # got, want

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self._stop = False
        self._rec = None  # (out, n, distance, note)
        self._pool = ThreadPoolExecutor(max_workers=1)  # simpan tidak blok preview

    def _finish_save(self, out, frames, rgb, K, distance, note):
        meta = save_capture(out, frames, rgb, K, dict(self.cfg), distance, note)
        rows = sigma_rows(np.stack(frames), float(K[0, 0]))
        return out, meta, rows

    def _saved(self, fut):
        try:
            out, meta, rows = fut.result()
        except Exception as e:
            import traceback; traceback.print_exc()
            self.status.emit(f"ERROR simpan: {e}")
            return
        self.status.emit("Rekam selesai")
        self.recorded.emit(out, meta, rows)

    def request_record(self, out: str, n: int, distance, note: str):
        self._rec = (out, n, distance, note)

    def stop(self):
        self._stop = True

    def run(self):
        try:
            p, depth_out, rgb_out = build_pipeline(self.cfg)
            dq = depth_out.createOutputQueue(maxSize=8, blocking=False)
            rq = rgb_out.createOutputQueue(maxSize=4, blocking=False)
            rec_frames: list[np.ndarray] = []
            rec_rgb = None
            with p:
                p.start()
                calib = p.getDefaultDevice().readCalibration()
                K = np.array(calib.getCameraIntrinsics(RGB, self.cfg["rgb_size"][0],
                             self.cfg["rgb_size"][1], keepAspectRatio=True))
                self.status.emit("Kamera aktif")
                print("[app] kamera aktif", flush=True)
                time.sleep(float(self.cfg.get("settle_s", 2.0)))
                last_emit = 0.0
                while not self._stop:
                    dmsg = dq.tryGet()
                    rmsg = rq.tryGet()
                    rgb = rmsg.getCvFrame() if rmsg is not None else None
                    depth = None
                    if dmsg is not None:
                        depth = np.array(dmsg.getFrame(), dtype=np.float32)
                        depth[depth == 0] = np.nan
                    if self._rec is not None:
                        if dmsg is not None:
                            rec_frames.append(np.array(dmsg.getFrame(), dtype=np.uint16, copy=True))
                        if rgb is not None:
                            rec_rgb = rgb
                        out, n, distance, note = self._rec
                        self.progress.emit(len(rec_frames), n)
                        if len(rec_frames) >= n:
                            self.status.emit(f"Menyimpan {out} ...")
                            fut = self._pool.submit(self._finish_save, out, rec_frames,
                                                     rec_rgb, K, distance, note)
                            fut.add_done_callback(self._saved)
                            rec_frames, rec_rgb, self._rec = [], None, None
                    now = time.time()
                    if (depth is not None or rgb is not None) and (now - last_emit) > 0.15:
                        # kirim versi kecil agar GUI tidak antre
                        rgb_s = cv2.resize(rgb, (640, 360)) if rgb is not None else None
                        dep_s = depth[::2, ::2].copy() if depth is not None else None
                        self.frame.emit(rgb_s, dep_s, K)
                        last_emit = now
                    else:
                        time.sleep(0.005)
        except Exception as e:
            import traceback; traceback.print_exc()
            self.status.emit(f"ERROR: {e}")


def depth_color(mm: np.ndarray, lo=300.0, hi=3000.0) -> np.ndarray:
    norm = np.clip((mm - lo) / (hi - lo), 0, 1)
    u8 = (np.nan_to_num(norm, nan=0) * 255).astype(np.uint8)
    vis = cv2.applyColorMap(u8, cv2.COLORMAP_JET)
    vis[~np.isfinite(mm)] = 0
    return vis


def to_qimage(bgr: np.ndarray) -> QtGui.QImage:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    return QtGui.QImage(rgb.data, w, h, ch * w, QtGui.QImage.Format_RGB888).copy()


class Main(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OAK-D Lite - Capture Skripsi")
        self.cfg = load_config(DEFAULT_CONFIG)
        self.worker = Worker(self.cfg)
        self._last_depth = None
        self._last_K = None
        self._build_ui()
        self.worker.frame.connect(self.on_frame)
        self.worker.status.connect(self.statusBar().showMessage)
        self.worker.recorded.connect(self.on_recorded)
        self.worker.progress.connect(self.on_progress)
        self.worker.start()

    def _build_ui(self):
        root = QtWidgets.QWidget()
        self.setCentralWidget(root)
        lay = QtWidgets.QHBoxLayout(root)

        left = QtWidgets.QVBoxLayout()
        lay.addLayout(left, 3)
        views = QtWidgets.QHBoxLayout()
        left.addLayout(views, 1)
        self.rgb_label = QtWidgets.QLabel(alignment=QtCore.Qt.AlignCenter)
        self.depth_label = QtWidgets.QLabel(alignment=QtCore.Qt.AlignCenter)
        for lab in (self.rgb_label, self.depth_label):
            lab.setMinimumSize(320, 240)
            lab.setStyleSheet("background:#111;color:#888;")
        rgb_box = QtWidgets.QVBoxLayout(); rgb_box.addWidget(QtWidgets.QLabel("RGB")); rgb_box.addWidget(self.rgb_label,1)
        dep_box = QtWidgets.QVBoxLayout(); dep_box.addWidget(QtWidgets.QLabel("Depth")); dep_box.addWidget(self.depth_label,1)
        views.addLayout(rgb_box,1); views.addLayout(dep_box,1)

        ctrl = QtWidgets.QGroupBox("Rekam")
        form = QtWidgets.QFormLayout(ctrl)
        self.out_edit = QtWidgets.QLineEdit(self._suggest_name())
        self.frames_spin = QtWidgets.QSpinBox(); self.frames_spin.setRange(1, 300); self.frames_spin.setValue(30)
        self.dist_spin = QtWidgets.QDoubleSpinBox(); self.dist_spin.setRange(0, 10); self.dist_spin.setDecimals(2); self.dist_spin.setValue(0.70)
        self.note_edit = QtWidgets.QLineEdit()
        self.delay_chk = QtWidgets.QCheckBox("Tunda 3 detik sebelum rekam")
        self.delay_chk.setChecked(True)
        self.btn_rec = QtWidgets.QPushButton("Rekam")
        self.btn_rec.clicked.connect(self.start_record)
        self.btn_snap = QtWidgets.QPushButton("Snapshot")
        self.btn_snap.clicked.connect(self.save_snapshot)
        self.btn_open = QtWidgets.QPushButton()
        self.btn_open.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_DirOpenIcon))
        self.btn_open.setToolTip("Buka folder data")
        self.btn_open.setFixedWidth(36)
        self.btn_open.clicked.connect(self.open_folder)
        out_row = QtWidgets.QHBoxLayout()
        out_row.addWidget(self.out_edit, 1)
        out_row.addWidget(self.btn_open)
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addWidget(self.btn_rec, 1)
        btn_row.addWidget(self.btn_snap)
        self.prog = QtWidgets.QProgressBar(); self.prog.setRange(0, 30)
        self.ready_label = QtWidgets.QLabel("Status: menunggu data")
        self.ready_label.setStyleSheet("padding:4px;border-radius:4px;background:#555;color:#fff;")
        form.addRow("Folder keluar", out_row)
        form.addRow("Frame", self.frames_spin)
        form.addRow("Jarak (m)", self.dist_spin)
        form.addRow("Catatan", self.note_edit)
        form.addRow("", self.delay_chk)
        form.addRow(btn_row)
        form.addRow(self.prog)
        form.addRow(self.ready_label)
        left.addWidget(ctrl)
        self.dist_spin.valueChanged.connect(self._auto_name)
        self.note_edit.textChanged.connect(self._auto_name)

        right = QtWidgets.QVBoxLayout()
        lay.addLayout(right, 2)
        self.glw = gl.GLViewWidget()
        self.glw.opts["distance"] = 2.5
        self.glw.setMinimumSize(360, 320)
        g = gl.GLGridItem(); g.scale(0.2, 0.2, 0.2); self.glw.addItem(g)
        ax = gl.GLAxisItem(); ax.setSize(0.3, 0.3, 0.3); self.glw.addItem(ax)
        self.scatter = gl.GLScatterPlotItem(size=2, color=(0.2, 0.8, 1.0, 0.8))
        self.glw.addItem(self.scatter)
        right.addWidget(self.glw, 2)

        self.metrics = QtWidgets.QPlainTextEdit(); self.metrics.setReadOnly(True)
        self.metrics.setMaximumBlockCount(200)
        self.metrics.setStyleSheet("font-family:Consolas,monospace;font-size:12px;")
        right.addWidget(self.metrics, 1)
        self.statusBar().showMessage("Menghubungkan kamera...")
        self._countdown = 0
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._tick_countdown)

    def _suggest_name(self):
        dist = getattr(self, "dist_spin", None)
        d = dist.value() if dist else 0.70
        note = getattr(self, "note_edit", None)
        n = note.text().strip() if note else ""
        slug = "".join(ch.lower() if ch.isalnum() else "_" for ch in n).strip("_")[:24]
        base = f"datar_{d:.2f}m".replace(".", "p")
        if slug:
            base = f"{base}_{slug}"
        return os.path.join("data", f"{base}_{datetime.now().strftime('%H%M%S')}")

    def _auto_name(self, *_):
        # jangan timpa kalau user sudah edit manual jauh; sederhana: update kalau masih pola auto
        cur = self.out_edit.text().strip().replace('\\','/')
        if cur.startswith("data/datar_") or cur.startswith("data/capture_") or not cur:
            self.out_edit.setText(self._suggest_name())

    def open_folder(self):
        path = self.out_edit.text().strip() or "data"
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            # buka folder hasil terakhir jika ada, else data/
            last = getattr(self, "_last_saved", None)
            path = last if last and os.path.isdir(last) else os.path.abspath("data")
        os.makedirs(path, exist_ok=True)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(path))

    def save_snapshot(self):
        os.makedirs("data/snapshots", exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        saved = []
        pm = self.rgb_label.pixmap()
        if pm and not pm.isNull():
            p = os.path.join("data", "snapshots", f"rgb_{ts}.png"); pm.save(p); saved.append(p)
        pm = self.depth_label.pixmap()
        if pm and not pm.isNull():
            p = os.path.join("data", "snapshots", f"depth_{ts}.png"); pm.save(p); saved.append(p)
        if saved:
            self.statusBar().showMessage("Snapshot: " + ", ".join(saved))
        else:
            self.statusBar().showMessage("Belum ada frame untuk snapshot")

    def start_record(self):
        out = self.out_edit.text().strip() or self._suggest_name()
        self.out_edit.setText(out)
        n = self.frames_spin.value()
        if not out:
            self.statusBar().showMessage("Folder keluar kosong"); return
        self.prog.setRange(0, n); self.prog.setValue(0)
        self.btn_rec.setEnabled(False)
        if self.delay_chk.isChecked():
            self._countdown = 3
            self.statusBar().showMessage(f"Mulai rekam dalam {self._countdown} dtk... lepas kamera")
            self._timer.start(1000)
        else:
            self._begin_record()

    def _tick_countdown(self):
        self._countdown -= 1
        if self._countdown > 0:
            self.statusBar().showMessage(f"Mulai rekam dalam {self._countdown} dtk... lepas kamera")
            return
        self._timer.stop()
        self._begin_record()

    def _begin_record(self):
        out = self.out_edit.text().strip()
        n = self.frames_spin.value()
        dist = self.dist_spin.value() or None
        note = self.note_edit.text().strip()
        self.statusBar().showMessage("Merekam...")
        self.worker.request_record(out, n, dist, note)

    @QtCore.Slot(object, object, object)
    def on_frame(self, rgb, depth_mm, K):
        now = time.time()
        if now - getattr(self, "_last_draw", 0) < 0.15:
            if depth_mm is not None:
                self._last_depth, self._last_K = depth_mm, K
            return
        self._last_draw = now
        if rgb is not None:
            self.rgb_label.setPixmap(QtGui.QPixmap.fromImage(to_qimage(rgb)).scaled(
                self.rgb_label.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.FastTransformation))
        if depth_mm is not None:
            self._last_depth = depth_mm
            self._last_K = K
            ds = depth_mm[::2, ::2]  # sudah setengah resolusi dari worker
            valid = np.isfinite(ds)
            vr = float(valid.mean())
            med = float(np.nanmedian(ds))
            std = float(np.nanstd(ds))
            vis = depth_color(depth_mm)
            self.depth_label.setPixmap(QtGui.QPixmap.fromImage(to_qimage(vis)).scaled(
                self.depth_label.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.FastTransformation))
            pts = pointcloud_from_depth(ds / 1000.0, float(K[0, 0]) / 2, float(K[1, 1]) / 2,
                                        float(K[0, 2]) / 2, float(K[1, 2]) / 2)
            self._show_cloud(pts)
            if now - getattr(self, "_tilt_t", 0) > 0.6:  # hemat: RANSAC tiap ~0,6 dtk
                self._tilt = self._plane_tilt(pts, med / 1000.0)
                self._tilt_t = now
            tilt = getattr(self, "_tilt", None)
            target = self.dist_spin.value() * 1000.0
            dist_ok = abs(med - target) <= target * 0.10 if target > 0 else False
            vr_ok = vr >= 0.60
            tilt_ok = tilt is not None and tilt < 5.0
            ready = dist_ok and vr_ok and tilt_ok
            if ready:
                self.ready_label.setText(
                    f"SIAP REKAM | median {med:.0f} mm ~ target {target:.0f} mm | valid {vr:.2f} | miring {tilt:.1f} deg")
                self.ready_label.setStyleSheet("padding:4px;border-radius:4px;background:#1b7f3a;color:#fff;")
            else:
                alasan = []
                if not dist_ok: alasan.append(f"median {med:.0f}mm != {target:.0f}mm")
                if not vr_ok: alasan.append(f"valid {vr:.2f} < 0.60")
                if not tilt_ok:
                    alasan.append("miring > 5 deg" if tilt is not None else "bidang belum terdeteksi")
                self.ready_label.setText("BELUM SIAP | " + "; ".join(alasan))
                self.ready_label.setStyleSheet("padding:4px;border-radius:4px;background:#8a2b2b;color:#fff;")
            tilt_s = f"{tilt:.1f}" if tilt is not None else "-"
            self.metrics.setPlainText(
                f"valid_ratio   {vr:.3f}\n"
                f"median_mm     {med:.1f}\n"
                f"target_mm     {target:.0f}\n"
                f"tilt_deg      {tilt_s}   (target < 5)\n"
                f"std_mm(frame) {std:.1f}\n"
                f"fx            {float(K[0,0]):.2f}\n\n"
                f"(std antar-frame dihitung setelah Rekam)")

    def on_progress(self, got, want):
        self.prog.setMaximum(want); self.prog.setValue(got)

    def _plane_tilt(self, pts, zmed):
        """Kemiringan sumbu optik vs bidang (deg, 0 = nadir). RANSAC cepat <=3000 titik."""
        sel = np.abs(pts[:, 2] - zmed) <= 0.10 * max(zmed, 1e-3)
        sub = pts[sel]
        if len(sub) < 200:
            return None
        sub = sub[:: max(1, len(sub) // 1500)]
        plane, _, _ = fit_plane_ransac(sub, 0.005, n_iter=150, rng=np.random.default_rng(0))
        if plane is None:
            return None
        return float(np.degrees(np.arccos(min(abs(plane[0][2]), 1.0))))

    def _show_cloud(self, pts, max_pts=12000):
        """Preview 3D live: pusatkan di median, warna kebiruan per kedalaman."""
        if len(pts) < 20:
            self.scatter.setData(pos=np.zeros((0, 3), np.float32))
            return
        if len(pts) > max_pts:
            pts = pts[:: max(1, len(pts) // max_pts)]
        p3 = (pts - np.median(pts, axis=0)).astype(np.float32)
        z = p3[:, 2]
        zn = (z - z.min()) / max(float(np.ptp(z)), 1e-6)
        colors = np.empty((len(p3), 4), np.float32)
        colors[:, 0] = zn
        colors[:, 1] = 0.6
        colors[:, 2] = 1.0 - zn
        colors[:, 3] = 0.85
        self.scatter.setData(pos=p3, color=colors, size=2)

    @QtCore.Slot(str, object, object)
    def on_recorded(self, folder, meta, rows):
        self.btn_rec.setEnabled(True)
        self._last_saved = os.path.abspath(folder)
        self.out_edit.setText(self._suggest_name())
        lines = [f"Tersimpan: {folder}", "",
                 f"valid_ratio   {meta['valid_ratio']:.3f}",
                 f"depth_median {meta['depth_median_mm']:.1f} mm",
                 f"std_median    {meta['std_median_mm']:.1f} mm",
                 f"fx            {meta['fx']:.2f}", "",
                 "sigma_eff (dari N frame):",
                 "  sel_px  cell_mm   sigma_mm"]
        for p, cell_mm, s, zmm in rows:
            lines.append(f"  {p:>4}   {cell_mm:>7.2f}   {s:>8.3f}")
        lines.append("")
        lines.append(f"z_median      {rows[0][3]:.1f} mm")
        self.metrics.setPlainText("\n".join(lines))
        med = np.load(os.path.join(folder, "depth_median.npy"))
        K = np.load(os.path.join(folder, "K.npy"))
        pts = pointcloud_from_depth(med, float(K[0, 0]), float(K[1, 1]), float(K[0, 2]), float(K[1, 2]))
        self._show_cloud(pts, max_pts=80000)

    def closeEvent(self, e):
        self.worker.stop()
        self.worker.wait(2000)
        e.accept()
        # Hindari crash native DepthAI Windows saat teardown.
        os._exit(0)


def main():
    pg.setConfigOptions(antialias=False)
    app = QtWidgets.QApplication([])
    w = Main()
    w.resize(1280, 760)
    w.show()
    app.exec()


if __name__ == "__main__":
    main()
