"""UI akuisisi OAK-D Lite: preview RGB/depth/3D + rekam + metrik.

Menjalankan kamera lewat pipeline capture.py (config dibekukan). Satu proses
memegang device; tutup depthai-viewer sebelum run.
Jalankan: python app.py
"""
from __future__ import annotations

import json
import csv
import os
import subprocess
import sys
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import cv2
import numpy as np

from PySide6 import QtCore, QtGui, QtWidgets
import pyqtgraph.opengl as gl
from capture import DEFAULT_CONFIG, build_pipeline, load_config
from pothole import fit_plane_ransac, pointcloud_from_depth

PIXELS = [1, 2, 4, 8, 16, 32]
MANIFEST_COLUMNS = [
    "session_id", "physical_hole_id", "identity_verified", "role", "primary_session",
    "unit", "path_rel", "frames_actual", "depth_unit", "label_version",
    "calibration_source", "status", "scene_id", "road_id", "scene_type",
    "surface_category", "hole_id", "negative_confirmed", "annotation_flag",
    "review_status", "split", "fold",
]


def capture_identity(identity: dict) -> str | None:
    required = ("road_id", "scene_id", "session_id")
    if any(not str(identity.get(key, "")).strip() for key in required):
        return "road_id, scene_id, dan session_id wajib diisi"
    if identity.get("scene_type") not in {"positive", "negative"}:
        return "Jenis adegan wajib dipilih"
    if identity.get("scene_type") == "positive" and not str(identity.get("hole_id", "")).strip():
        return "hole_id wajib untuk adegan positif"
    if identity.get("scene_type") == "positive":
        try:
            if float(identity.get("physical_depth_mm", "")) <= 20:
                return "Calon positif harus terukur lebih dari 20 mm"
        except (TypeError, ValueError):
            return "Kedalaman fisik positif wajib terukur dalam mm"
        if not identity.get("identity_verified"):
            return "Verifikasi identitas lubang fisik wajib"
    if identity.get("scene_type") == "negative":
        if not identity.get("negative_confirmed"):
            return "Konfirmasi manual area negatif wajib"
        if identity.get("surface_category") not in {"intact", "rough", "flat_patch", "thin_crack"}:
            return "Kategori permukaan negatif wajib dipilih"
    return None


def ensure_unused_output(path: str) -> None:
    if os.path.exists(path) and os.listdir(path):
        raise FileExistsError(f"Folder rekaman sudah berisi berkas: {path}")


def identity_exists(data_root: str, identity: dict) -> bool:
    if not os.path.isdir(data_root):
        return False
    failed_attempts = 0
    for folder, _, files in os.walk(data_root):
        if "meta.json" not in files:
            continue
        try:
            with open(os.path.join(folder, "meta.json"), encoding="utf-8") as stream:
                meta = json.load(stream)
            saved = meta.get("identity", {})
        except (OSError, json.JSONDecodeError):
            continue
        if saved.get("session_id") == identity["session_id"]:
            return True

        same_scene = saved.get("scene_id") == identity["scene_id"]
        same_hole = bool(identity.get("hole_id")) and saved.get("hole_id") == identity["hole_id"]
        if same_hole and not same_scene:
            return True
        if not same_scene:
            continue
        if (saved.get("hole_id", "") != identity.get("hole_id", "") or
                saved.get("scene_type") != identity.get("scene_type")):
            return True

        status = str(meta.get("status", "captured")).strip().casefold()
        retryable_failure = (
            status in {"failed", "interrupted", "capture_failed", "capture_interrupted"}
            or status.startswith("error rekaman terputus:")
            or status.startswith("error:")
        )
        if not retryable_failure:
            return True
        failed_attempts += 1

    # A04 permits exactly one retry after a technical acquisition failure.
    return failed_attempts >= 2


def interrupted_record_status(got: int, wanted: int) -> str:
    return f"ERROR rekaman terputus: {got}/{wanted} bingkai"


def manifest_row(meta: dict, path_rel: str, identity: dict) -> dict:
    return dict(
        session_id=identity["session_id"],
        physical_hole_id=identity.get("hole_id", ""),
        identity_verified="true" if identity.get("identity_verified") else "false",
        role="main", primary_session="true", unit="scene", path_rel=path_rel,
        frames_actual=meta.get("frames", ""), depth_unit="mm", label_version=meta.get("label_version", ""),
        calibration_source="depthai_device", status=meta.get("status", "captured"),
        scene_id=identity["scene_id"], road_id=identity["road_id"],
        scene_type=identity["scene_type"], surface_category=identity.get("surface_category", ""),
        hole_id=identity.get("hole_id", ""),
        negative_confirmed="1" if identity.get("negative_confirmed") else "0",
        annotation_flag=meta.get("annotation_flag", "0"),
        review_status=meta.get("review_status", "pending_review"), split="", fold="",
    )


def write_manifest(path: str, rows: list[dict]) -> None:
    session_ids = [str(row.get("session_id", "")).strip() for row in rows]
    scene_ids = [str(row.get("scene_id", "")).strip() for row in rows]
    if any(not value for value in session_ids + scene_ids):
        raise ValueError("session_id dan scene_id wajib diisi sebelum ekspor")
    if len(set(session_ids)) != len(session_ids) or len(set(scene_ids)) != len(scene_ids):
        raise ValueError("session_id atau scene_id duplikat")
    with open(path, "x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=MANIFEST_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def validate_model_bundle(bundle: dict) -> list[str]:
    errors = []
    if bundle.get("schema_version") != 1 or bundle.get("methodology_version") != 28:
        errors.append("versi paket tidak cocok")
    if bundle.get("is_example") or bundle.get("status") != "ready":
        errors.append("paket contoh atau belum siap")
    baseline = bundle.get("baseline", {}).get("threshold_mm")
    if not isinstance(baseline, (int, float)) or not np.isfinite(baseline) or baseline <= 0:
        errors.append("ambang baseline mm belum valid")
    if bundle.get("main_probability_threshold") != 0.5 or bundle.get("probability_operator") != ">=":
        errors.append("ambang probabilitas utama tidak cocok")
    if bundle.get("units") != {"h_mm": "mm", "theta_deg": "deg", "kappa": "1",
                                "R_mm": "mm", "sigma_z_mm": "mm", "baseline_threshold": "mm"}:
        errors.append("satuan fitur atau baseline tidak cocok")
    expected = {"M1": ["h_mm"], "M2": ["h_mm", "theta_deg", "kappa", "R_mm"],
                "M3": ["h_mm", "sigma_z_mm"],
                "M4": ["h_mm", "theta_deg", "kappa", "R_mm", "sigma_z_mm"]}
    models = bundle.get("models", {})
    for name, order in expected.items():
        model = models.get(name, {})
        if model.get("feature_order") != order:
            errors.append(f"{name}: urutan fitur tidak cocok")
        count = len(order)
        for key in ("mean", "scale", "weights"):
            value = model.get(key)
            if not isinstance(value, list) or len(value) != count:
                errors.append(f"{name}: dimensi {key} tidak cocok")
                continue
            if not all(isinstance(x, (int, float)) and np.isfinite(x) for x in value):
                errors.append(f"{name}: {key} tidak berhingga")
            if key == "scale" and any(x <= 0 for x in value):
                errors.append(f"{name}: skala harus positif")
        if not isinstance(model.get("intercept"), (int, float)) or not np.isfinite(model["intercept"]):
            errors.append(f"{name}: intercept belum valid")
        threshold = model.get("sensitivity_threshold")
        if not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
            errors.append(f"{name}: ambang sensitivitas belum valid")
    return errors


def read_model_bundle(path: str) -> tuple[dict | None, list[str]]:
    try:
        with open(path, encoding="utf-8") as stream:
            bundle = json.load(stream)
    except (OSError, json.JSONDecodeError) as error:
        return None, [f"paket tidak dapat dibaca: {error}"]
    return bundle, validate_model_bundle(bundle)


def prediction_view(results: dict, mode: str) -> dict:
    if mode not in {"raw", "pp"}:
        raise ValueError("mode harus raw atau pp")
    return {method: item.get(mode) for method, item in results.items()}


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
                 distance: float | None, note: str, identity: dict | None = None) -> dict:
    ensure_unused_output(out)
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
                socket="CAM_A", size=cfg["rgb_size"],
                fx=float(K[0][0]), fy=float(K[1][1]),
                cx=float(K[0][2]), cy=float(K[1][2]),
                valid_ratio=float(np.isfinite(med).mean()),
                depth_median_mm=float(np.nanmedian(med)),
                std_median_mm=float(np.nanmedian(std)),
                git_commit=commit, timestamp=datetime.now().isoformat(timespec="seconds"),
                identity=identity or {}, status="captured", review_status="pending_review",
                label_version="rgb-polygon-v2", annotation_flag="0")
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

    def _finish_save(self, out, frames, rgb, K, distance, note, identity):
        meta = save_capture(out, frames, rgb, K, dict(self.cfg), distance, note, identity)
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

    def request_record(self, out: str, n: int, distance, note: str, identity: dict):
        self._rec = (out, n, distance, note, identity)

    def stop(self):
        self._stop = True

    def run(self):
        rec_frames: list[np.ndarray] = []
        try:
            import depthai as dai

            p, depth_out, rgb_out = build_pipeline(self.cfg)
            dq = depth_out.createOutputQueue(maxSize=8, blocking=False)
            rq = rgb_out.createOutputQueue(maxSize=4, blocking=False)
            rec_rgb = None
            with p:
                p.start()
                calib = p.getDefaultDevice().readCalibration()
                K = np.array(calib.getCameraIntrinsics(dai.CameraBoardSocket.CAM_A, self.cfg["rgb_size"][0],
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
                        out, n, distance, note, identity = self._rec
                        self.progress.emit(len(rec_frames), n)
                        if len(rec_frames) >= n:
                            self.status.emit(f"Menyimpan {out} ...")
                            fut = self._pool.submit(self._finish_save, out, rec_frames,
                                                     rec_rgb, K, distance, note, identity)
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
                if self._rec is not None:
                    _, n, _, _, _ = self._rec
                    self.status.emit(interrupted_record_status(len(rec_frames), n))
                    self._rec = None
        except Exception as e:
            import traceback; traceback.print_exc()
            if self._rec is not None:
                self.status.emit(interrupted_record_status(len(rec_frames), self._rec[1]))
                self._rec = None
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
    def __init__(self, connect_device: bool = True):
        super().__init__()
        self.setWindowTitle("OAK-D Lite - Capture Skripsi")
        self.cfg = load_config(DEFAULT_CONFIG)
        self.worker = Worker(self.cfg)
        self._last_depth = None
        self._last_K = None
        self._segment_cache = None
        self._build_ui()
        self.worker.frame.connect(self.on_frame)
        self.worker.status.connect(self.on_worker_status)
        self.worker.recorded.connect(self.on_recorded)
        self.worker.progress.connect(self.on_progress)
        if connect_device:
            self.worker.start()
        else:
            self.statusBar().showMessage("Mode tanpa perangkat")

    def _build_ui(self):
        self.tabs = QtWidgets.QTabWidget()
        root = QtWidgets.QWidget()
        self.tabs.addTab(root, "Akuisisi Data")
        self.tabs.addTab(self._build_segmentation_page(), "Segmentasi")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self.tabs)
        lay = QtWidgets.QHBoxLayout(root)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(14)

        preview_column = QtWidgets.QVBoxLayout()
        lay.addLayout(preview_column, 3)
        preview_group = QtWidgets.QGroupBox("Pratinjau langsung")
        views = QtWidgets.QHBoxLayout(preview_group)
        self.rgb_label = QtWidgets.QLabel(alignment=QtCore.Qt.AlignCenter)
        self.depth_label = QtWidgets.QLabel(alignment=QtCore.Qt.AlignCenter)
        self.rgb_label.setMinimumSize(260, 190)
        self.depth_label.setMinimumSize(260, 190)
        for label in (self.rgb_label, self.depth_label):
            label.setStyleSheet("background:#171717;color:#aaa;border:1px solid #444")
        rgb_box = QtWidgets.QVBoxLayout()
        rgb_box.addWidget(QtWidgets.QLabel("RGB acuan"))
        rgb_box.addWidget(self.rgb_label, 1)
        depth_box = QtWidgets.QVBoxLayout()
        depth_box.addWidget(QtWidgets.QLabel("Kedalaman"))
        depth_box.addWidget(self.depth_label, 1)
        cloud_box = QtWidgets.QVBoxLayout()
        cloud_box.addWidget(QtWidgets.QLabel("Point cloud"))
        self.glw = gl.GLViewWidget()
        self.glw.opts["distance"] = 2.5
        self.glw.setMinimumSize(260, 190)
        self.glw.setStyleSheet("background:#171717;border:1px solid #444")
        grid = gl.GLGridItem()
        grid.scale(0.2, 0.2, 0.2)
        self.glw.addItem(grid)
        axis = gl.GLAxisItem()
        axis.setSize(0.3, 0.3, 0.3)
        self.glw.addItem(axis)
        self.scatter = gl.GLScatterPlotItem(size=2, color=(0.2, 0.8, 1.0, 0.8))
        self.glw.addItem(self.scatter)
        cloud_box.addWidget(self.glw, 1)
        views.addLayout(rgb_box, 1)
        views.addLayout(depth_box, 1)
        views.addLayout(cloud_box, 1)
        preview_column.addWidget(preview_group, 1)
        self.metrics = QtWidgets.QPlainTextEdit()
        self.metrics.setReadOnly(True)
        self.metrics.setMaximumHeight(105)
        self.metrics.setPlaceholderText("Diagnostik pratinjau muncul setelah perangkat tersambung.")
        preview_column.addWidget(self.metrics)

        controls_scroll = QtWidgets.QScrollArea()
        controls_scroll.setWidgetResizable(True)
        controls = QtWidgets.QWidget()
        controls_scroll.setWidget(controls)
        control_column = QtWidgets.QVBoxLayout(controls)
        lay.addWidget(controls_scroll, 2)

        identity_group = QtWidgets.QGroupBox("Identitas adegan")
        self.identity_form = QtWidgets.QFormLayout(identity_group)
        identity_form = self.identity_form
        identity_form.setFieldGrowthPolicy(QtWidgets.QFormLayout.ExpandingFieldsGrow)
        self.out_edit = QtWidgets.QLineEdit(self._suggest_name())
        self.identity_fields = {key: QtWidgets.QLineEdit() for key in
                                ("road_id", "scene_id", "session_id", "hole_id")}
        self.identity_fields["scene_id"].setPlaceholderText("ID baru untuk tiap adegan")
        self.identity_fields["session_id"].setPlaceholderText("ID unik untuk rekaman ini")
        self.identity_fields["hole_id"].setPlaceholderText("Khusus adegan positif")
        self.physical_depth_edit = QtWidgets.QLineEdit()
        self.physical_depth_edit.setPlaceholderText("Kedalaman calon positif dalam mm")
        self.scene_type = QtWidgets.QComboBox()
        self.scene_type.addItem("Pilih jenis adegan", "")
        self.scene_type.addItem("Positif", "positive")
        self.scene_type.addItem("Negatif", "negative")
        self.scene_type.currentIndexChanged.connect(self._update_scene_fields)
        self.surface_category = QtWidgets.QComboBox()
        for label, value in (("Pilih permukaan negatif", ""), ("Utuh", "intact"),
                             ("Kasar", "rough"), ("Tambalan rata", "flat_patch"),
                             ("Retak tipis", "thin_crack")):
            self.surface_category.addItem(label, value)
        self.negative_confirmed = QtWidgets.QCheckBox("Konfirmasi area ini benar-benar tanpa lubang")
        self.identity_verified = QtWidgets.QCheckBox("ID lubang fisik sudah diverifikasi")
        for key, label in (("road_id", "ID ruas"), ("scene_id", "ID adegan"),
                           ("session_id", "ID sesi"), ("hole_id", "ID lubang")):
            identity_form.addRow(label, self.identity_fields[key])
        identity_form.addRow("Jenis adegan", self.scene_type)
        identity_form.addRow("Kedalaman positif (mm)", self.physical_depth_edit)
        identity_form.addRow("Kategori negatif", self.surface_category)
        identity_form.addRow("", self.negative_confirmed)
        identity_form.addRow("", self.identity_verified)
        control_column.addWidget(identity_group)

        record_group = QtWidgets.QGroupBox("Perekaman")
        form = QtWidgets.QFormLayout(record_group)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.ExpandingFieldsGrow)
        self.frames_spin = QtWidgets.QSpinBox()
        self.frames_spin.setRange(1, 300)
        self.frames_spin.setValue(30)
        self.dist_spin = QtWidgets.QDoubleSpinBox()
        self.dist_spin.setRange(0, 10)
        self.dist_spin.setDecimals(2)
        self.dist_spin.setValue(0.70)
        self.note_edit = QtWidgets.QLineEdit()
        self.delay_chk = QtWidgets.QCheckBox("Tunda 3 detik sebelum rekam")
        self.delay_chk.setChecked(False)
        self.btn_rec = QtWidgets.QPushButton("Rekam")
        self.btn_rec.clicked.connect(self.start_record)
        self.btn_snap = QtWidgets.QPushButton("Snapshot")
        self.btn_snap.clicked.connect(self.save_snapshot)
        self.btn_manifest = QtWidgets.QPushButton("Ekspor manifest")
        self.btn_manifest.clicked.connect(self._export_manifest)
        self.btn_annotate = QtWidgets.QPushButton("Anotasi RGB")
        self.btn_annotate.clicked.connect(self._open_annotation)
        self.btn_open = QtWidgets.QPushButton("Buka folder")
        self.btn_open.clicked.connect(self.open_folder)
        form.addRow("Folder sesi", self.out_edit)
        form.addRow("Frame (kandidat B02)", self.frames_spin)
        form.addRow("Jarak nominal (m)", self.dist_spin)
        form.addRow("Catatan", self.note_edit)
        form.addRow("", self.delay_chk)
        control_column.addWidget(record_group)
        actions = QtWidgets.QHBoxLayout()
        actions.addWidget(self.btn_rec, 1)
        actions.addWidget(self.btn_annotate)
        actions.addWidget(self.btn_manifest)
        control_column.addLayout(actions)
        self.feedback_label = QtWidgets.QLabel("Isi identitas adegan untuk mengaktifkan rekaman.")
        self.feedback_label.setWordWrap(True)
        self.feedback_label.setStyleSheet("padding:8px;background:#303a40;color:#fff")
        control_column.addWidget(self.feedback_label)
        utilities = QtWidgets.QHBoxLayout()
        utilities.addWidget(self.btn_snap)
        utilities.addWidget(self.btn_open)
        control_column.addLayout(utilities)
        self.btn_annotate.setEnabled(False)
        self.prog = QtWidgets.QProgressBar()
        self.prog.setRange(0, 30)
        form.addRow(self.prog)
        self.ready_label = QtWidgets.QLabel("Status akuisisi menunggu perangkat")
        self.ready_label.setWordWrap(True)
        form.addRow(self.ready_label)
        control_column.addStretch(1)
        self.dist_spin.valueChanged.connect(self._auto_name)
        self.note_edit.textChanged.connect(self._auto_name)
        self._update_scene_fields()
        self._countdown = 0
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._tick_countdown)

    def _update_scene_fields(self):
        positive = self.scene_type.currentData() == "positive"
        negative = self.scene_type.currentData() == "negative"
        for widget in (self.identity_fields["hole_id"], self.physical_depth_edit, self.identity_verified):
            widget.setVisible(positive)
            label = self.identity_form.labelForField(widget)
            if label is not None:
                label.setVisible(positive)
        for widget in (self.surface_category, self.negative_confirmed):
            widget.setVisible(negative)
            label = self.identity_form.labelForField(widget)
            if label is not None:
                label.setVisible(negative)

    def _build_segmentation_page(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        controls = QtWidgets.QHBoxLayout()
        self.compare_mode = QtWidgets.QComboBox()
        self.compare_mode.addItems(["Compare All", "Single method"])
        self.raw_pp_mode = QtWidgets.QComboBox()
        self.raw_pp_mode.addItems(["Raw", "PP"])
        self.raw_pp_mode.currentIndexChanged.connect(self._set_segment_view)
        self.capture_segment_button = QtWidgets.QPushButton("Capture & Segment")
        self.capture_segment_button.clicked.connect(self._segment_unavailable)
        self.load_bundle_button = QtWidgets.QPushButton("Periksa paket model")
        self.load_bundle_button.clicked.connect(self._check_bundle)
        controls.addWidget(self.compare_mode)
        controls.addWidget(self.raw_pp_mode)
        controls.addWidget(self.capture_segment_button)
        controls.addWidget(self.load_bundle_button)
        layout.addLayout(controls)
        self.segment_status = QtWidgets.QLabel(
            "Belum ada paket model final. Metode ditampilkan sebagai belum tersedia.")
        layout.addWidget(self.segment_status)
        grid = QtWidgets.QGridLayout()
        self.segment_panels = {}
        for index, name in enumerate(("RGB", "Baseline", "M1", "M2", "M3", "M4")):
            panel = QtWidgets.QLabel(f"{name}\nBelum tersedia")
            panel.setAlignment(QtCore.Qt.AlignCenter)
            panel.setMinimumSize(180, 130)
            panel.setStyleSheet("background:#171717;color:#bbb;border:1px solid #444;padding:8px")
            grid.addWidget(panel, index // 3, index % 3)
            self.segment_panels[name] = panel
        layout.addLayout(grid, 1)
        return page

    def _segment_unavailable(self):
        self.segment_status.setText("Metode belum tersedia karena paket model final belum siap.")

    def _on_tab_changed(self, index):
        if index == 1:
            self.compare_mode.setCurrentText("Compare All")
            self.raw_pp_mode.setCurrentText("Raw")

    def _check_bundle(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Pilih bundle JSON", "", "JSON (*.json)")
        if not path:
            return
        _, errors = read_model_bundle(path)
        self.segment_status.setText("Paket siap diperiksa lebih lanjut." if not errors else
                                    "Metode belum tersedia: " + "; ".join(errors))

    def _open_annotation(self):
        folder = getattr(self, "_last_saved", None)
        if not folder:
            self.statusBar().showMessage("Rekam sesi dahulu untuk anotasi RGB")
            return
        identity = getattr(self, "_last_identity", {})
        scene_type = identity.get("scene_type", "positive")
        args = [sys.executable, os.path.join(os.path.dirname(__file__), "annotate.py"),
                "edit", folder, scene_type or "positive"]
        if scene_type == "negative" and identity.get("negative_confirmed"):
            args.append("--negative-confirmed")
        subprocess.Popen(args)
        self.statusBar().showMessage("Editor anotasi RGB dibuka")

    def _set_segment_view(self):
        if self._segment_cache is None:
            return
        mode = self.raw_pp_mode.currentText().lower()
        visible = prediction_view(self._segment_cache, mode)
        for name, panel in self.segment_panels.items():
            if name == "RGB":
                continue
            panel.setText(f"{name}\n{'hasil tersimpan' if visible.get(name) is not None else 'belum tersedia'}")

    def _record_identity(self):
        identity = {key: field.text().strip() for key, field in self.identity_fields.items()}
        identity.update(scene_type=self.scene_type.currentData(),
                        surface_category=self.surface_category.currentData(),
                        physical_depth_mm=self.physical_depth_edit.text().strip(),
                        negative_confirmed=self.negative_confirmed.isChecked(),
                        identity_verified=self.identity_verified.isChecked())
        return identity

    def _identity_duplicate(self, identity):
        return identity_exists(os.path.abspath("data"), identity)

    def _export_manifest(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Ekspor manifest A+", "manifest.csv", "CSV (*.csv)")
        if not path:
            return
        rows = []
        data_root = os.path.abspath("data")
        if os.path.isdir(data_root):
            for folder, _, files in os.walk(data_root):
                if "meta.json" not in files:
                    continue
                try:
                    with open(os.path.join(folder, "meta.json"), encoding="utf-8") as stream:
                        meta = json.load(stream)
                except (OSError, json.JSONDecodeError):
                    continue
                identity = meta.get("identity", {})
                if capture_identity(identity) is None:
                    relative = os.path.relpath(folder, os.path.dirname(os.path.abspath(__file__)))
                    rows.append(manifest_row(meta, relative.replace("\\", "/"), identity))
        try:
            write_manifest(path, rows)
        except (OSError, ValueError) as error:
            self.statusBar().showMessage(f"Ekspor manifest gagal: {error}")
            return
        self.statusBar().showMessage(f"Manifest diekspor: {path}. Label belum tentu berstatus frozen untuk loader main_pending.")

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
        identity = self._record_identity()
        error = capture_identity(identity)
        if error:
            self._record_message(error, error=True)
            for key in ("road_id", "scene_id", "session_id"):
                if not self.identity_fields[key].text().strip():
                    self.identity_fields[key].setFocus()
                    break
            return
        if self._identity_duplicate(identity):
            self._record_message("ID sesi/adegan sudah dipakai. Isi ID baru untuk rekaman ini.", error=True)
            return
        try:
            ensure_unused_output(out)
        except FileExistsError:
            self._record_message("Folder keluaran sudah berisi berkas. Pilih folder baru.", error=True)
            return
        n = self.frames_spin.value()
        if not out:
            self._record_message("Folder sesi wajib diisi.", error=True)
            return
        self.prog.setRange(0, n); self.prog.setValue(0)
        self.btn_rec.setEnabled(False)
        if self.delay_chk.isChecked():
            self._countdown = 3
            self._record_message(f"Siap merekam dalam {self._countdown} detik. Jauhkan tangan dari kamera.")
            self._timer.start(1000)
        else:
            self._begin_record()

    def _record_message(self, message, error=False):
        self.feedback_label.setText(message)
        color = "#512d2d" if error else "#303a40"
        self.feedback_label.setStyleSheet(f"padding:8px;background:{color};color:#fff")
        self.statusBar().showMessage(message)

    def _tick_countdown(self):
        self._countdown -= 1
        if self._countdown > 0:
            self._record_message(f"Siap merekam dalam {self._countdown} detik. Jauhkan tangan dari kamera.")
            return
        self._timer.stop()
        self._begin_record()

    def _begin_record(self):
        if not self.worker.isRunning():
            self.btn_rec.setEnabled(True)
            self._record_message("Kamera tidak aktif. Sambungkan kamera lalu buka ulang aplikasi.", error=True)
            return
        out = self.out_edit.text().strip()
        n = self.frames_spin.value()
        dist = self.dist_spin.value() or None
        note = self.note_edit.text().strip()
        self._record_message(f"Merekam bingkai 0 dari {n}…")
        self.worker.request_record(out, n, dist, note, self._record_identity())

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
            self.ready_label.setText(
                f"Catatan pratinjau | kedalaman {med:.0f} mm, target nominal {target:.0f} mm, "
                f"valid {vr:.2f}, kemiringan {tilt:.1f}°; tinjau manual, bukan gerbang lulus"
                if tilt is not None else
                f"Catatan pratinjau | kedalaman {med:.0f} mm, target nominal {target:.0f} mm, "
                f"valid {vr:.2f}; bidang belum terdeteksi, tinjau manual")
            self.ready_label.setStyleSheet("padding:4px;border-radius:4px;background:#555;color:#fff;")
            tilt_s = f"{tilt:.1f}" if tilt is not None else "-"
            self.metrics.setPlainText(
                f"valid_ratio   {vr:.3f}\n"
                f"median_mm     {med:.1f}\n"
                f"target_mm     {target:.0f}\n"
                f"tilt_deg      {tilt_s}   (kandidat §9.2, belum final)\n"
                f"std_mm(frame) {std:.1f}\n"
                f"fx            {float(K[0,0]):.2f}\n\n"
                f"(std antar-frame dihitung setelah Rekam)")

    def on_progress(self, got, want):
        self.prog.setMaximum(want); self.prog.setValue(got)

    @QtCore.Slot(str)
    def on_worker_status(self, message):
        self.statusBar().showMessage(message)
        if message.startswith("ERROR"):
            self._record_message(message, error=True)
            self.btn_rec.setEnabled(True)
        elif message.startswith("Menyimpan") or message == "Rekam selesai":
            self._record_message(message)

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
        if len(pts) < 20:
            self.scatter.setData(pos=np.zeros((0, 3), np.float32))
            return
        if len(pts) > max_pts:
            pts = pts[::max(1, len(pts) // max_pts)]
        centered = (pts - np.median(pts, axis=0)).astype(np.float32)
        depth = centered[:, 2]
        shade = (depth - depth.min()) / max(float(np.ptp(depth)), 1e-6)
        colors = np.column_stack((shade, np.full(len(shade), 0.6), 1 - shade,
                                  np.full(len(shade), 0.85))).astype(np.float32)
        self.scatter.setData(pos=centered, color=colors, size=2)

    @QtCore.Slot(str, object, object)
    def on_recorded(self, folder, meta, rows):
        self.btn_rec.setEnabled(True)
        self._record_message(
            f"Rekaman tersimpan di {folder}. Untuk rekaman berikutnya, isi scene_id dan session_id baru.")
        self.btn_annotate.setEnabled(True)
        self._last_saved = os.path.abspath(folder)
        self._last_identity = dict(meta.get("identity", {}))
        self.identity_fields["scene_id"].clear()
        self.identity_fields["session_id"].clear()
        self.identity_fields["hole_id"].clear()
        self.surface_category.setCurrentIndex(0)
        self.negative_confirmed.setChecked(False)
        self.identity_verified.setChecked(False)
        self.physical_depth_edit.clear()
        self._segment_cache = None
        for name, panel in self.segment_panels.items():
            panel.setText(f"{name}\nHasil sesi sebelumnya dibersihkan")
        rgb = cv2.imread(os.path.join(folder, "rgb.png"))
        if rgb is not None:
            self.segment_panels["RGB"].setPixmap(QtGui.QPixmap.fromImage(to_qimage(rgb)).scaled(
                self.segment_panels["RGB"].size(), QtCore.Qt.KeepAspectRatio,
                QtCore.Qt.SmoothTransformation))
            self.segment_panels["RGB"].setText("")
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

    def closeEvent(self, e):
        was_running = self.worker.isRunning()
        if was_running:
            self.worker.stop()
            self.worker.wait(2000)
        e.accept()
        # Hindari crash native DepthAI Windows saat teardown.
        if was_running:
            os._exit(0)


def main():
    app = QtWidgets.QApplication([])
    w = Main()
    w.resize(1280, 760)
    w.show()
    app.exec()


if __name__ == "__main__":
    main()
