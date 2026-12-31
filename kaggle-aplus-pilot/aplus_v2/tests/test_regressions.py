from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

from aplus_v2.config import candidates, default_config
from aplus_v2.dataio import preflight_inputs
from aplus_v2.features import compute_local_features
from aplus_v2.io_utils import atomic_npz, atomic_write_json, sha256_file
from aplus_v2.manifest import (MANIFEST_IDENTITY_VERSION, active_groups, manifest_fingerprint,
                               read_manifest, validate_manifest)
from aplus_v2.pipeline import FEATURES_VERSION, candidate_name
from aplus_v2.runner import (_available_features_root, _code_fingerprint,
                             _execution_fingerprint, _import_source_folds, _prepare_feature_cache,
                             _validate_run_identity, _validate_source, _verify_fold,
                             _verify_fold_identity)
from aplus_v2.tools.package_data import (ALLOWLIST, build_plan, validate_archive_structure,
                                         write_archive)


PACKAGE_ROOT = Path(__file__).resolve().parents[1].parent
TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "manifest_template.csv"


def write_npy_header(path: Path, shape: tuple[int, ...], dtype: str) -> None:
    descriptor = {"descr": np.lib.format.dtype_to_descr(np.dtype(dtype)),
                  "fortran_order": False, "shape": shape}
    with path.open("wb") as handle:
        np.lib.format.write_array_header_2_0(handle, descriptor)


def create_session(root: Path, row: dict, frames_override: int | None = None) -> None:
    folder = root / Path(*row["path_rel"].replace("\\", "/").split("/"))
    folder.mkdir(parents=True, exist_ok=True)
    frame_count = int(frames_override if frames_override is not None else row["frames_actual"])
    write_npy_header(folder / "depth_frames.npy", (frame_count, 720, 1280), "uint16")
    write_npy_header(folder / "K.npy", (3, 3), "float64")
    write_npy_header(folder / "labels_gt.npy", (720, 1280), "uint8")
    (folder / "meta.json").write_text(json.dumps({
        "frames": frame_count, "fps": 15.0, "size": [1280, 720],
        "fx": 981.8876, "fy": 981.8876, "cx": 630.9347, "cy": 370.795,
    }), encoding="utf-8")
    (folder / "rgb.png").write_bytes(b"must-not-package")


def tiny_prediction(path: Path) -> str:
    atomic_npz(path, y=np.array([0, 1], dtype=np.uint8),
               baseline_pred=np.array([0, 1], dtype=np.uint8),
               **{f"prob_M{i}": np.array([0.2, 0.8]) for i in range(1, 5)})
    return sha256_file(path)


class KaggleRegressionTests(unittest.TestCase):
    def test_main_package_requires_split_and_includes_rgb_without_mixing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); data = root / "data"; data.mkdir()
            manifest = root / "main.csv"
            fields = ["session_id", "path_rel", "role", "split", "scene_type"]
            rows = [{"session_id": "D1", "path_rel": "raw/D1", "role": "main", "split": "development", "scene_type": "positive"},
                    {"session_id": "T1", "path_rel": "raw/T1", "role": "main", "split": "test", "scene_type": "positive"}]
            with manifest.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
                writer.writeheader(); writer.writerows(rows)
            for row in rows:
                folder = data / row["path_rel"]
                folder.mkdir(parents=True)
                for name in ("depth_frames.npy", "K.npy", "labels_gt.npy", "meta.json", "rgb.png"):
                    (folder / name).write_bytes(name.encode())
            with self.assertRaisesRegex(ValueError, "explicit_development_or_test_split"):
                build_plan(data, manifest)
            invalid_manifest = root / "invalid-split.csv"
            invalid_rows = [dict(row) for row in rows]
            invalid_rows[0]["split"] = "pilot"
            with invalid_manifest.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
                writer.writeheader(); writer.writerows(invalid_rows)
            with self.assertRaisesRegex(ValueError, "invalid_split"):
                build_plan(data, invalid_manifest, split="development")
            plan = build_plan(data, manifest, split="development")
            self.assertEqual([row["session_id"] for row in plan["rows"]], ["D1"])
            self.assertEqual(len(plan["entries"]), 5)
            archive = root / "development.zip"
            result = write_archive(plan, archive)
            self.assertEqual(result["session_ids"], ["D1"])
            with ZipFile(archive) as packed:
                self.assertIn("sessions/D1/rgb.png", packed.namelist())
                self.assertNotIn("sessions/T1/rgb.png", packed.namelist())

    def test_data_zip_rewrites_manifest_and_preflight_uses_same_root(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            local_data = base / "local-data"; local_data.mkdir()
            rows = read_manifest(TEMPLATE)
            original_manifest = base / "local-manifest.csv"
            fieldnames = list(rows[0])
            with original_manifest.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
                writer.writeheader(); writer.writerows(rows)
            original_bytes = original_manifest.read_bytes()
            for row in rows:
                create_session(local_data, row)
            excluded = dict(rows[0]); excluded.update({"session_id": "EXCLUDED", "role": "excluded",
                                                       "path_rel": "missing-must-be-ignored"})
            with original_manifest.open("a", encoding="utf-8", newline="") as handle:
                csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n").writerow(excluded)
            original_bytes = original_manifest.read_bytes()

            plan = build_plan(local_data, original_manifest)
            self.assertEqual(len(plan["entries"]), 44)
            self.assertEqual(len(plan["rows"]), 11)
            self.assertEqual(plan["excluded_ids"], ["EXCLUDED"])
            self.assertTrue(all(row["path_rel"] == f"sessions/{row['session_id']}" for row in plan["rows"]))

            data_zip = base / "pilot-data.zip"
            check = write_archive(plan, data_zip)
            self.assertEqual(check["session_count"], 11)
            self.assertEqual(check["session_file_count"], 44)
            self.assertEqual(check["member_count"], 45)
            self.assertEqual(original_manifest.read_bytes(), original_bytes)
            with ZipFile(data_zip) as archive:
                names = set(archive.namelist())
                self.assertEqual(len(names), 45)
                self.assertNotIn("sessions/L01/rgb.png", names)
                self.assertEqual(archive.read("manifest.csv").splitlines()[1].decode().split(",")[6],
                                 "sessions/L01")

            extracted = base / "mounted-input"; extracted.mkdir()
            with ZipFile(data_zip) as archive:
                archive.extractall(extracted)
            packed_rows = read_manifest(extracted / "manifest.csv")
            self.assertEqual(len(packed_rows), 11)
            preflight = preflight_inputs(packed_rows, extracted)
            self.assertTrue(preflight["ok"], preflight["missing_or_invalid"])
            self.assertEqual(len(preflight["sessions"]), 11)
            self.assertEqual(sum(sum(s["files"].values()) for s in preflight["sessions"]), 44)

            cfg = default_config("pilot_diagnostic_session")
            cfg["manifest"] = str(extracted / "manifest.csv")
            cfg["paths"]["data_root"] = str(extracted)
            cfg["sessions"] = []
            cfg_path = base / "working-config.json"
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
            from aplus_v2.runner import cmd_plan, cmd_preflight, cmd_validate
            valid = cmd_validate(str(cfg_path), str(PACKAGE_ROOT), str(extracted / "manifest.csv"))
            plan_out = cmd_plan(str(cfg_path), repo_root=str(PACKAGE_ROOT),
                                manifest_override=str(extracted / "manifest.csv"))
            input_out = cmd_preflight(str(cfg_path), str(PACKAGE_ROOT), str(extracted / "manifest.csv"))
            self.assertTrue(valid["config_ok"] and valid["manifest_ok"])
            self.assertFalse(valid["protocol_ready"])
            self.assertEqual(plan_out["n_groups"], 11)
            self.assertEqual(plan_out["n_combos"], 18)
            self.assertEqual(plan_out["n_baseline_thresholds"], 9)
            self.assertTrue(input_out["inputs_ok"])

    def test_data_packager_negative_cases_are_specific(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td); data = base / "data"; data.mkdir()
            manifest = base / "manifest.csv"
            manifest.write_text("session_id,role,path_rel,frames_actual,depth_unit\nS1,pilot,one,30,mm\n",
                                encoding="utf-8")
            with self.assertRaisesRegex(FileNotFoundError, "missing_session_file:S1:depth_frames.npy"):
                build_plan(data, manifest)
            with self.assertRaisesRegex(FileNotFoundError, "manifest"):
                build_plan(data, base / "missing.csv")
            one = {"session_id": "S1", "role": "pilot", "path_rel": "one"}
            create_session(data, {**one, "frames_actual": "30"})
            dup_path = base / "dup-path.csv"
            dup_path.write_text("session_id,role,path_rel\nS1,pilot,one\nS2,pilot,one\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate_session_path"):
                build_plan(data, dup_path)
            duplicate_id = base / "dup-id.csv"
            duplicate_id.write_text("session_id,role,path_rel\nS1,pilot,one\nS1,pilot,two\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate_session_id"):
                build_plan(data, duplicate_id)
            with self.assertRaisesRegex(FileNotFoundError, "data_root_not_found"):
                build_plan(base / "wrong-root", manifest)

            wrong_frames = [{"session_id": "L01", "path_rel": "one", "frames_actual": "29",
                             "depth_unit": "mm", "role": "pilot"}]
            failed = preflight_inputs(wrong_frames, data)
            self.assertFalse(failed["ok"])
            self.assertIn("L01:frame_count:29!=30", failed["missing_or_invalid"])

    def test_preflight_fails_for_missing_member_and_wrong_root(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); folder = root / "sessions" / "S1"; folder.mkdir(parents=True)
            row = {"session_id": "S1", "path_rel": "sessions/S1", "frames_actual": "27",
                   "depth_unit": "mm", "role": "pilot"}
            write_npy_header(folder / "depth_frames.npy", (27, 720, 1280), "uint16")
            write_npy_header(folder / "K.npy", (3, 3), "float64")
            write_npy_header(folder / "labels_gt.npy", (720, 1280), "uint8")
            failed = preflight_inputs([row], root)
            self.assertFalse(failed["ok"])
            self.assertIn("S1:missing:meta.json", failed["missing_or_invalid"])
            wrong = preflight_inputs([row], root / "other")
            self.assertFalse(wrong["ok"])

    def test_complete_feature_cache_reuse_does_not_call_extractor(self):
        import aplus_v2.runner as runner
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            row = {"session_id": "S1", "physical_hole_id": "UNKNOWN_S1", "identity_verified": "false",
                   "role": "pilot", "primary_session": "true", "unit": "session_proxy", "path_rel": "S1",
                   "frames_actual": "27", "depth_unit": "mm", "label_version": "manual_old",
                   "calibration_source": "K.npy", "status": "diagnostic"}
            session = root / "data" / "S1"; session.mkdir(parents=True)
            for name in ALLOWLIST:
                (session / name).write_bytes(f"source-{name}".encode())
            cfg = default_config("pilot_diagnostic_session")
            cfg.update({"run_id": "cache-reuse", "sessions": ["S1"]})
            cfg["paths"]["data_root"] = "data"
            rows = [row]
            manifest_hash = manifest_fingerprint(rows)
            run_dir = root / "output"; features = run_dir / "features"; folder = features / "S1"
            folder.mkdir(parents=True)
            artifact_hashes = {}
            names = ["shared.npz"] + [candidate_name(c) + ".npz" for c in candidates(cfg)]
            for name in names:
                path = folder / name; path.write_bytes(f"artifact-{name}".encode())
                artifact_hashes[name] = sha256_file(path)
            source_hashes = {name: sha256_file(session / name) for name in ALLOWLIST}
            meta = {"session_id": "S1", "feature_version": FEATURES_VERSION,
                    "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                    "manifest_fingerprint": manifest_hash,
                    "config_fingerprint": _execution_fingerprint(cfg),
                    "code_fingerprint": _code_fingerprint(),
                    "source_sha256": source_hashes, "artifacts_sha256": artifact_hashes}
            atomic_write_json(folder / "meta.json", meta)
            with patch.object(runner, "prepare_session_features", side_effect=AssertionError("cache must be reused")):
                result = _prepare_feature_cache(cfg, rows, {"S1": ["S1"]}, root, run_dir, manifest_hash)
            self.assertEqual(result["state"], "complete")
            self.assertEqual(result["sessions"], ["S1"])

    def test_plane_refit_maps_sparse_valid_points_back_to_original_grid(self):
        from aplus_v2 import plane
        fixed_plane = (np.array([0.0, 0.0, 1.0]), -1.0)
        for case, invalid, expected_count, expected_sides in (
            ("center-invalid", [(1, 1)], 8, (3, 3, 3, 3)),
            ("multiple", [(0, 1), (1, 1), (2, 1)], 6, (3, 3, 2, 2)),
            ("edge", [(0, 0)], 8, (2, 3, 2, 3)),
            ("all-valid", [], 9, (3, 3, 3, 3)),
            ("nan-center", [(1, 1)], 8, (3, 3, 3, 3)),
        ):
            with self.subTest(case=case):
                grid = np.zeros((3, 3, 3), dtype=np.float64)
                grid[..., 2] = 1.0
                valid = np.ones((3, 3), dtype=bool)
                for y, x in invalid:
                    valid[y, x] = False
                if case == "nan-center":
                    grid[1, 1, 2] = np.nan
                    valid[1, 1] = True
                used_lengths = []

                def fake_sor(points, **kwargs):
                    return np.asarray(points)

                def fake_ransac(points, *args):
                    return fixed_plane, len(points)

                def fake_lsq(points):
                    used_lengths.append(len(points))
                    return fixed_plane

                with patch.object(plane, "_sor_voxel", side_effect=fake_sor), \
                     patch.object(plane, "_ransac_plane", side_effect=fake_ransac), \
                     patch.object(plane, "_lsq_plane", side_effect=fake_lsq):
                    result = plane.fit_plane_aplus(grid, valid, box_xyxy=(1, 1, 1, 1),
                                                   min_points=3, refit_passes=2)
                self.assertTrue(result["ok"], result)
                self.assertEqual(used_lengths, [expected_count, expected_count])
                for i in (1, 2):
                    self.assertEqual(result[f"refit{i}_points_used"], expected_count)
                    self.assertEqual(result[f"refit{i}_inliers"], expected_count)
                    self.assertEqual(tuple(result[f"refit{i}_support_{side}"]
                                           for side in ("left", "right", "top", "bottom")), expected_sides)
        all_invalid = np.zeros((3, 3), dtype=bool)
        grid = np.ones((3, 3, 3), dtype=np.float64)
        with patch.object(plane, "_sor_voxel", side_effect=AssertionError("candidate stage must stop first")):
            failed = plane.fit_plane_aplus(grid, all_invalid, box_xyxy=(1, 1, 1, 1), min_points=1)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["reason"], "too_few_peripheral_candidates")

    def test_theta_uses_local_z_regression_and_is_normal_orientation_invariant(self):
        self.assertEqual(FEATURES_VERSION, "aplus_v2-kaggle-r4.1")
        yy, xx = np.mgrid[:9, :9]
        x = (xx - 4) * 0.002
        y = (yy - 4) * 0.02
        noise = np.where((xx + yy) % 2 == 0, -0.005, 0.005)
        z = 1.0 + 0.4 * x + 0.1 * y + noise
        grid = np.stack((x, y, z), axis=-1)
        valid = np.ones((9, 9), dtype=bool)
        out = compute_local_features(grid, valid, [0, 0, -1], 1.0,
                                     window_px=5, min_valid_points_abs=25)
        pts = grid[2:7, 2:7].reshape(-1, 3).astype(np.float32).astype(np.float64)
        design = np.column_stack((pts[:, 0], pts[:, 1], np.ones(len(pts))))
        a, b, _ = np.linalg.lstsq(design, pts[:, 2], rcond=None)[0]
        local_normal = np.array([-a, -b, 1.0])
        local_normal /= np.linalg.norm(local_normal)
        expected = np.degrees(np.arccos(abs(float(local_normal @ np.array([0.0, 0.0, -1.0])))))
        eigenvalues, eigenvectors = np.linalg.eigh(np.cov(pts.T, bias=True))
        pca_theta = np.degrees(np.arccos(abs(float(eigenvectors[:, 0] @ np.array([0.0, 0.0, -1.0])))))

        self.assertAlmostEqual(float(out["theta_deg"][4, 4]), float(expected), delta=1e-3)
        self.assertGreater(abs(float(out["theta_deg"][4, 4]) - float(pca_theta)), 30.0)
        reversed_ref = compute_local_features(grid, valid, [0, 0, 1], -1.0,
                                              window_px=5, min_valid_points_abs=25)
        self.assertAlmostEqual(float(out["theta_deg"][4, 4]),
                               float(reversed_ref["theta_deg"][4, 4]), delta=1e-5)

    def test_inclusive_minimum_points_with_exact_integer_support(self):
        yy, xx = np.mgrid[-20:21, -20:21]
        grid = np.stack((0.001 * xx, 0.001 * yy,
                         0.7 + 0.0003 * xx + 0.0002 * yy), axis=-1)
        for support in (199, 200, 201):
            valid = (np.abs(yy) < 5) & (np.abs(xx) <= 10)
            valid[25, 10:10 + support - 189] = True
            self.assertEqual(int(valid.sum()), support)
            for window in (21, 31, 41):
                with self.subTest(support=support, window=window):
                    out = compute_local_features(grid, valid, [0, 0, -1], 0.7,
                                                 window_px=window, min_valid_points_abs=200)
                    self.assertEqual(int(out["local_count"][20, 20]), support)
                    self.assertEqual(bool(out["geom_valid"][20, 20]), support >= 200)
                    self.assertEqual(bool(np.isfinite(out["theta_deg"][20, 20])), support >= 200)

    def test_runtime_paths_do_not_change_logical_fingerprints_but_science_does(self):
        cfg_a = default_config("pilot_diagnostic_session")
        cfg_a.update({"run_id": "same-run", "seed": 0})
        rows_a = [{"session_id": "L01", "physical_hole_id": "UNKNOWN_L01", "identity_verified": "false",
                   "role": "pilot", "primary_session": "true", "unit": "session_proxy",
                   "path_rel": "pilot data/L01_ITK", "frames_actual": "30", "depth_unit": "mm",
                   "label_version": "manual_old", "calibration_source": "K.npy", "status": "diagnostic"}]
        cfg_b = json.loads(json.dumps(cfg_a))
        cfg_b["manifest"] = "D:/new/input/manifest.csv"
        cfg_b["paths"].update({"data_root": "D:/new/input", "output_root": "D:/new/output",
                               "scratch_root": "D:/new/scratch", "checkpoint_source": "D:/old/run",
                               "feature_cache_source": "D:/old/run"})
        rows_b = [dict(rows_a[0], path_rel="sessions/L01")]
        self.assertEqual(_execution_fingerprint(cfg_a), _execution_fingerprint(cfg_b))
        self.assertEqual(manifest_fingerprint(rows_a), manifest_fingerprint(rows_b))
        changed_seed = json.loads(json.dumps(cfg_b)); changed_seed["seed"] = 4
        self.assertNotEqual(_execution_fingerprint(cfg_b), _execution_fingerprint(changed_seed))
        changed_label = [dict(rows_b[0], label_version="new_labels")]
        self.assertNotEqual(manifest_fingerprint(rows_b), manifest_fingerprint(changed_label))

    def test_source_checkpoint_relocation_cache_reuse_and_resume_inventory(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source_root = base / "source-A"; source_root.mkdir()
            moved_manifest = base / "moved" / "manifest.csv"; moved_manifest.parent.mkdir()
            cfg_a = default_config("pilot_diagnostic_session")
            cfg_a.update({"run_id": "r2-recovery", "sessions": ["G1", "G2", "G3"]})
            cfg_a["manifest"] = str(base / "original" / "manifest.csv")
            cfg_a["paths"].update({"data_root": str(base / "data-a"), "output_root": str(base / "output-a"),
                                   "scratch_root": str(base / "scratch-a")})
            rows_a = []
            for sid in ("G1", "G2", "G3"):
                rows_a.append({"session_id": sid, "physical_hole_id": f"UNKNOWN_{sid}",
                               "identity_verified": "false", "role": "pilot", "primary_session": "true",
                               "unit": "session_proxy", "path_rel": f"local/{sid}", "frames_actual": "27",
                               "depth_unit": "mm", "label_version": "manual_old",
                               "calibration_source": "K.npy", "status": "diagnostic"})
            source_run = source_root / "output-a" / cfg_a["profile"] / cfg_a["run_id"]
            _validate_run_identity(source_run, cfg_a, rows_a)
            manifest_hash = manifest_fingerprint(rows_a)
            feature_root = source_run / "features"; feature_root.mkdir()
            session_meta_hashes = {}
            artifact_hashes = {}
            for row in rows_a:
                sid = row["session_id"]; folder = feature_root / sid; folder.mkdir()
                artifacts = ["shared.npz"] + [candidate_name(c) + ".npz" for c in default_config()["features"].get("candidate_list", [])]
                if len(artifacts) == 1:
                    from aplus_v2.config import candidates
                    artifacts += [candidate_name(c) + ".npz" for c in candidates(cfg_a)]
                hashes = {}
                for name in artifacts:
                    path = folder / name; path.write_bytes((sid + name).encode())
                    hashes[name] = sha256_file(path)
                meta = {"session_id": sid, "feature_version": FEATURES_VERSION,
                        "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                        "manifest_fingerprint": manifest_hash,
                        "config_fingerprint": _execution_fingerprint(cfg_a),
                        "code_fingerprint": _code_fingerprint(),
                        "source_sha256": {name: f"{sid}-{name}-hash" for name in ALLOWLIST},
                        "artifacts_sha256": hashes}
                metap = folder / "meta.json"; atomic_write_json(metap, meta)
                session_meta_hashes[sid] = sha256_file(metap)
            feature_index = {"state": "complete", "sessions": [r["session_id"] for r in rows_a],
                             "groups": active_groups(rows_a, cfg_a["profile"]),
                             "manifest_fingerprint": manifest_hash,
                             "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                             "config_fingerprint": _execution_fingerprint(cfg_a),
                             "code_fingerprint": _code_fingerprint(),
                             "session_meta_sha256": session_meta_hashes}
            atomic_write_json(source_run / "feature_manifest.json", feature_index)
            for gid in ("G1", "G2"):
                folder = source_run / "folds" / gid; folder.mkdir(parents=True)
                pred = folder / "predictions.npz"; pred_hash = tiny_prediction(pred)
                record = {"state": "done", "group_id": gid,
                          "outer_train_groups": sorted(g for g in ("G1", "G2", "G3") if g != gid),
                          "predictions_file": pred.name, "predictions_sha256": pred_hash,
                          "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                          "active_group_ids": ["G1", "G2", "G3"],
                          "split_unit": "session_proxy", "seed": int(cfg_a["seed"]),
                          "sampling_algorithm": cfg_a["sampling"]["algorithm"],
                          "sampling_max_points": int(cfg_a["sampling"]["max_points_per_hole"]),
                          "profile": cfg_a["profile"], "run_id": cfg_a["run_id"],
                          "manifest_fingerprint": manifest_hash,
                          "config_fingerprint": _execution_fingerprint(cfg_a),
                          "code_fingerprint": _code_fingerprint(), "features_version": FEATURES_VERSION}
                atomic_write_json(folder / "result.json", record)

            source_snapshot = {str(p.relative_to(source_root)): sha256_file(p)
                               for p in source_root.rglob("*") if p.is_file()}
            cfg_b = json.loads(json.dumps(cfg_a))
            cfg_b["manifest"] = str(moved_manifest)
            cfg_b["paths"].update({"data_root": str(base / "data-b"), "output_root": str(base / "output-b"),
                                   "scratch_root": str(base / "scratch-b"),
                                   "checkpoint_source": str(source_run), "feature_cache_source": str(source_run)})
            rows_b = [dict(row, path_rel=f"sessions/{row['session_id']}") for row in rows_a]
            target_run = base / "output-b" / cfg_b["profile"] / cfg_b["run_id"]
            self.assertEqual(_execution_fingerprint(cfg_a), _execution_fingerprint(cfg_b))
            self.assertEqual(manifest_fingerprint(rows_a), manifest_fingerprint(rows_b))
            self.assertEqual(_validate_source(source_run, cfg_b, rows_b)["run_id"], cfg_b["run_id"])
            _validate_run_identity(target_run, cfg_b, rows_b)
            cache = _available_features_root(target_run, cfg_b, base, rows_b)
            self.assertEqual(cache, feature_root)
            imported = _import_source_folds(source_run, target_run, cfg_b, rows_b,
                                            {"G1": ["G1"], "G2": ["G2"], "G3": ["G3"]})
            self.assertEqual(imported, ["G1", "G2"])
            groups = {"G1": ["G1"], "G2": ["G2"], "G3": ["G3"]}
            done = {}
            for gid in groups:
                record = _verify_fold(target_run, gid)
                if record:
                    _verify_fold_identity(record, cfg_b, rows_b, gid, groups)
                    done[gid] = record
            requested_group = "G3"
            self.assertEqual(sorted(done), ["G1", "G2"])
            self.assertEqual([g for g in sorted(groups) if g not in done], [requested_group])
            self.assertEqual(source_snapshot,
                             {str(p.relative_to(source_root)): sha256_file(p)
                              for p in source_root.rglob("*") if p.is_file()})

            cfg_c = json.loads(json.dumps(cfg_b))
            cfg_c["paths"]["checkpoint_source"] = str(target_run)
            cfg_c["paths"]["feature_cache_source"] = str(source_run)
            third_run = base / "output-c" / cfg_c["profile"] / cfg_c["run_id"]
            _validate_run_identity(third_run, cfg_c, rows_b)
            self.assertEqual(_available_features_root(third_run, cfg_c, base, rows_b), feature_root)
            imported_again = _import_source_folds(target_run, third_run, cfg_c, rows_b, groups)
            self.assertEqual(imported_again, ["G1", "G2"])

    def test_resume_rejects_scientific_mismatch_and_old_identity_contract(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = default_config("pilot_diagnostic_session"); cfg["run_id"] = "r2-negative"
            rows = [{"session_id": "S1", "physical_hole_id": "UNKNOWN_S1", "identity_verified": "false",
                     "role": "pilot", "primary_session": "true", "unit": "session_proxy",
                     "path_rel": "old/S1", "frames_actual": "27", "depth_unit": "mm",
                     "label_version": "manual_old", "calibration_source": "K.npy", "status": "diagnostic"}]
            source = root / "source"; source.mkdir()
            source_run = source / "run"
            source_run.mkdir()
            (source_run / "run_meta.json").write_text(json.dumps({"identity_contract_version": "old-path-based-v1"}), encoding="utf-8")
            with self.assertRaisesRegex(Exception, "checkpoint_source_identity_contract_unsupported"):
                _validate_source(source_run, cfg, rows)
            self.assertNotEqual(manifest_fingerprint(rows), manifest_fingerprint([dict(rows[0], label_version="manual_new")]))
            self.assertNotEqual(manifest_fingerprint(rows), manifest_fingerprint([dict(rows[0], session_id="S2")]))

            compatible_source = root / "compatible-source"
            _validate_run_identity(compatible_source, cfg, rows)
            self.assertEqual(_validate_source(compatible_source, cfg, rows)["run_id"], cfg["run_id"])
            changed_seed = json.loads(json.dumps(cfg)); changed_seed["seed"] += 1
            with self.assertRaisesRegex(Exception, "checkpoint_source_incompatible:execution_fingerprint"):
                _validate_source(compatible_source, changed_seed, rows)

            groups = {"S1": ["S1"], "S2": ["S2"], "S3": ["S3"]}
            record = {"profile": cfg["profile"], "run_id": cfg["run_id"], "group_id": "S2",
                      "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                      "manifest_fingerprint": manifest_fingerprint(rows),
                      "config_fingerprint": _execution_fingerprint(cfg),
                      "code_fingerprint": _code_fingerprint(), "features_version": FEATURES_VERSION,
                      "active_group_ids": sorted(groups), "seed": int(cfg["seed"]),
                      "sampling_algorithm": cfg["sampling"]["algorithm"],
                      "sampling_max_points": int(cfg["sampling"]["max_points_per_hole"]),
                      "split_unit": "session_proxy", "outer_train_groups": ["S1", "S3"]}
            with self.assertRaisesRegex(Exception, "fold_checkpoint_incompatible:group_id"):
                _verify_fold_identity(record, cfg, rows, "S1", groups)
            record["group_id"] = "S1"
            record["outer_train_groups"] = ["S2"]
            with self.assertRaisesRegex(Exception, "fold_checkpoint_incompatible:outer_train_groups"):
                _verify_fold_identity(record, cfg, rows, "S1", groups)


if __name__ == "__main__":
    unittest.main()
