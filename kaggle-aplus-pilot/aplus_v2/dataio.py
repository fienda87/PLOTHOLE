from __future__ import annotations

import ast
import json
import struct
from pathlib import Path

import numpy as np


def npy_header(path: str | Path) -> dict:
    """Read only the NPY header; never map or inspect array payload bytes."""
    with Path(path).open("rb") as f:
        magic = f.read(6)
        if magic != b"\x93NUMPY":
            raise ValueError("not an NPY file")
        major, minor = f.read(2)
        if major == 1:
            hlen = struct.unpack("<H", f.read(2))[0]
        elif major in (2, 3):
            hlen = struct.unpack("<I", f.read(4))[0]
        else:
            raise ValueError(f"unsupported NPY version {major}.{minor}")
        header = f.read(hlen)
    if len(header) != hlen:
        raise ValueError("truncated NPY header")
    meta = ast.literal_eval(header.decode("latin1").strip())
    if not isinstance(meta, dict) or not {"descr", "fortran_order", "shape"}.issubset(meta):
        raise ValueError("malformed NPY header")
    dtype = np.dtype(meta["descr"])
    return {"shape": tuple(meta["shape"]), "dtype": dtype.str, "dtype_kind": dtype.kind,
            "fortran_order": bool(meta["fortran_order"])}


def safe_session_path(data_root: str | Path, path_rel: str) -> Path:
    root = Path(data_root).resolve()
    path = (root / Path(path_rel)).resolve()
    if path != root and root not in path.parents:
        raise ValueError(f"session path escapes DATA_ROOT: {path_rel}")
    return path


def preflight_session(path: Path, row: dict) -> dict:
    result = {"session_id": row.get("session_id"), "path_rel": row.get("path_rel"), "files": {}, "errors": []}
    required = {"depth_frames.npy": (3, None), "K.npy": (2, (3, 3)), "labels_gt.npy": (2, None), "meta.json": None}
    headers = {}
    for name, expected in required.items():
        file_path = path / name
        result["files"][name] = file_path.is_file()
        if not file_path.is_file():
            result["errors"].append(f"missing:{name}")
            continue
        if name.endswith(".npy"):
            try:
                h = npy_header(file_path)
                headers[name] = h
                if h["dtype_kind"] not in "biuf":
                    result["errors"].append(f"dtype:{name}:numeric_required:{h['dtype']}")
                if expected and len(h["shape"]) != expected[0]:
                    result["errors"].append(f"rank:{name}:{h['shape']}")
                if expected and expected[1] is not None and h["shape"] != expected[1]:
                    result["errors"].append(f"shape:{name}:{h['shape']}")
            except Exception as exc:
                result["errors"].append(f"header:{name}:{type(exc).__name__}:{exc}")
    if (row.get("role") or "").strip().lower() == "main":
        result["files"]["rgb.png"] = (path / "rgb.png").is_file()
        if not result["files"]["rgb.png"]:
            result["errors"].append("missing:rgb.png")
    if "depth_frames.npy" in headers:
        shape = headers["depth_frames.npy"]["shape"]
        result["depth_shape"] = list(shape)
        try:
            if int(row.get("frames_actual", "")) != shape[0]:
                result["errors"].append(f"frame_count:{row.get('frames_actual')}!={shape[0]}")
        except (TypeError, ValueError):
            result["errors"].append("frame_count:invalid_manifest")
    if "labels_gt.npy" in headers and "depth_frames.npy" in headers:
        if headers["labels_gt.npy"]["shape"] != headers["depth_frames.npy"]["shape"][1:]:
            result["errors"].append("shape:labels_not_on_depth_grid")
    if "K.npy" in headers and "depth_frames.npy" in headers:
        h, w = headers["depth_frames.npy"]["shape"][1:]
        result["resolution"] = [w, h]
        if h != 720 or w != 1280:
            result["errors"].append(f"resolution:expected_1280x720_got_{w}x{h}")
    meta_path = path / "meta.json"
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
            result["metadata"] = {k: meta.get(k) for k in ("frames", "fps", "distance_m", "size", "socket", "fx", "fy", "cx", "cy")}
            if (row.get("role") or "").strip().lower() == "main":
                if not all(meta.get(k) is not None for k in ("size", "fx", "fy", "cx", "cy", "socket")):
                    result["errors"].append("metadata:main_rgb_registration_fields_missing")
            if "depth_frames.npy" in headers and meta.get("frames") is not None and int(meta["frames"]) != headers["depth_frames.npy"]["shape"][0]:
                result["errors"].append("metadata_frame_count_mismatch")
            if "depth_frames.npy" in headers and meta.get("size") and list(meta["size"]) != [headers["depth_frames.npy"]["shape"][2], headers["depth_frames.npy"]["shape"][1]]:
                result["errors"].append("metadata_resolution_mismatch")
        except Exception as exc:
            result["errors"].append(f"metadata_invalid:{type(exc).__name__}:{exc}")
    if row.get("depth_unit") not in {"mm", "m"}:
        result["errors"].append("depth_unit_missing_or_invalid")
    result["headers"] = {k: {"shape": list(v["shape"]), "dtype": v["dtype"]} for k, v in headers.items()}
    result["ok"] = not result["errors"]
    return result


def preflight_inputs(rows: list[dict], data_root: str | Path) -> dict:
    sessions = []
    for row in rows:
        if row.get("role", "").lower() == "excluded":
            continue
        try:
            path = safe_session_path(data_root, row["path_rel"])
            sessions.append(preflight_session(path, row))
        except Exception as exc:
            sessions.append({"session_id": row.get("session_id"), "ok": False,
                             "errors": [f"path:{type(exc).__name__}:{exc}"]})
    return {"ok": bool(sessions) and all(s["ok"] for s in sessions), "sessions": sessions,
            "missing_or_invalid": [f"{s.get('session_id')}:{e}" for s in sessions for e in s.get("errors", [])]}


def load_session_arrays(path: Path) -> dict:
    """Execution-only loader. Call only after mode authorization and header preflight."""
    return {"depth_frames": np.load(path / "depth_frames.npy", mmap_mode="r", allow_pickle=False),
            "K": np.load(path / "K.npy", allow_pickle=False),
            "labels": np.load(path / "labels_gt.npy", mmap_mode="r", allow_pickle=False)}


def read_metadata(path: Path) -> dict:
    return json.loads((path / "meta.json").read_text(encoding="utf-8-sig"))
