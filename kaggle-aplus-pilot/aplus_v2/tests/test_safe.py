from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from aplus_v2.config import MODE_TOKENS, candidates, default_config, validate_config
from aplus_v2.dataio import npy_header, preflight_inputs
from aplus_v2.features import (build_veval, build_vdepth, compute_local_features,
                               stack_statistics, audit_d6_prefixes, render_d6_visuals)
from aplus_v2.io_utils import atomic_npz, atomic_write_json, sha256_file
from aplus_v2.manifest import active_groups, check_main_activation, validate_manifest, main_allocation_status
from aplus_v2.metrics import average_precision_continuous, score_binary, summarize_h05, paired_bootstrap
from aplus_v2.pipeline import (FEATURES_VERSION, PipelineDependencies, aggregate_records,
                               run_outer_fold_controller, select_main_geometry,
                               select_main_baseline_threshold, select_main_model_threshold,
                               main_output_conditions)
from aplus_v2.plane import global_refit_selection_mask, select_plane_candidate_points
from aplus_v2.runner import (SafetyBlock, _code_fingerprint, _execution_fingerprint,
                             _import_source_folds, _validate_run_identity,
                             _verify_fold, _verify_fold_identity, cmd_execute)
from aplus_v2.manifest import MANIFEST_IDENTITY_VERSION
from aplus_v2.sampling import indices_hash, stratified_sample_indices, main_train_sample_indices
from aplus_v2.security import require_permit
from aplus_v2.splits import all_nested_splits, verify_each_group_tested_once, stratified_group_folds


class SafePipelineTests(unittest.TestCase):
    def test_v28_main_threshold_grid_selection_and_output_conditions(self):
        self.assertEqual(select_main_baseline_threshold({t: {"H1": 0.5} for t in range(2, 21)})["threshold"], 5)
        scores = {t: {"H1": 1.0 if t in (48, 52) else 0.0} for t in range(20, 71, 2)}
        self.assertEqual(select_main_model_threshold(scores)["threshold_hundredths"], 48)
        scores[70] = {"H2": 0.5}
        with self.assertRaisesRegex(ValueError, "threshold_scene_sets_not_comparable"):
            select_main_model_threshold(scores)
        scores[70] = {"H1": float("nan")}
        with self.assertRaisesRegex(ValueError, "threshold_score_undefined"):
            select_main_model_threshold(scores)
        candidate = {"window_px": 21, "voxel_mm": 2, "ransac_inlier_mm": 3}
        row = {"candidate": candidate, "positive_scene_scores": {"P1": {m: .5 for m in ("M1", "M2", "M3", "M4")}}}
        higher_iou = {"candidate": {"window_px": 31, "voxel_mm": 2, "ransac_inlier_mm": 3},
                      "positive_scene_scores": {"P1": {m: .6 for m in ("M1", "M2", "M3", "M4")}},
                      "negative_fpr_summary": {m: {"mean": 1.0} for m in ("M1", "M2", "M3", "M4")}}
        self.assertEqual(select_main_geometry([row, higher_iou])["candidate"], higher_iou["candidate"])
        conditions = main_output_conditions({m: .5 for m in ("M1", "M2", "M3", "M4")})
        self.assertEqual(len(conditions), 18)
        self.assertEqual(sum(c["method"] == "Baseline-A" for c in conditions), 1)

    def test_v28_geometry_selection_blocks_unknown_failure_and_skips_confirmed_candidate_failure(self):
        good = {"candidate": {"window_px": 21, "voxel_mm": 2, "ransac_inlier_mm": 3},
                "positive_scene_scores": {"P1": {m: .5 for m in ("M1", "M2", "M3", "M4")}}}
        specific = {"candidate": {"window_px": 31, "voxel_mm": 2, "ransac_inlier_mm": 3},
                    "failure": True, "failure_scope": "candidate_specific"}
        unknown = {**specific, "failure_scope": "unclassified"}
        self.assertEqual(select_main_geometry([good, specific])["candidate"], good["candidate"])
        with self.assertRaisesRegex(ValueError, "unclassified_candidate_failure_blocks_selection"):
            select_main_geometry([good, unknown])

    def test_v28_sampling_handles_rare_class_and_uniform_negative(self):
        mask = np.ones(1001, dtype=bool); labels = np.zeros(1001, dtype=bool); labels[0] = True
        sample = main_train_sample_indices(mask, labels, scene_type="positive", max_n=1000)
        self.assertEqual((sample["n_pos"], sample["n_neg"]), (1, 999))
        neg = main_train_sample_indices(mask, np.zeros_like(labels), scene_type="negative", seed=4, max_n=100)
        again = main_train_sample_indices(mask, np.zeros_like(labels), scene_type="negative", seed=4, max_n=100)
        self.assertEqual(indices_hash(neg["idx"]), indices_hash(again["idx"]))
        self.assertEqual(len(np.unique(neg["idx"])), 100)

    def test_main_training_sample_indices_are_reproducible_and_model_shared(self):
        from aplus_v2.pipeline import _main_training_samples, production_dependencies
        positive_y = np.array([1] * 10 + [0] * 90, dtype=np.uint8)
        negative_y = np.zeros(80, dtype=np.uint8)
        rows = [{"session_id": "P1", "scene_type": "positive"},
                {"session_id": "N1", "scene_type": "negative"}]
        data = {"P1": {"X": np.zeros((100, 5), dtype=np.float32), "y": positive_y},
                "N1": {"X": np.zeros((80, 5), dtype=np.float32), "y": negative_y}}
        deps = production_dependencies("main_pending")
        one = _main_training_samples(rows, data, max_points=10, seed=0, deps=deps)
        two = _main_training_samples(rows, data, max_points=10, seed=0, deps=deps)
        self.assertEqual(one["hashes"], two["hashes"])
        for sid in ("P1", "N1"):
            np.testing.assert_array_equal(one["indices"][sid], two["indices"][sid])
        self.assertEqual(one["indices"]["P1"].size, 10)
        self.assertEqual(int(np.count_nonzero(positive_y[one["indices"]["P1"]])), 1)

    def test_v28_h05_fpr_pp_and_bootstrap_contract(self):
        gt = np.array([[1, 0, 0], [0, 0, 0], [0, 0, 1]], dtype=bool)
        veval = np.ones_like(gt); pred = np.zeros_like(gt)
        scored = summarize_h05(pred, gt, veval, scene_type="positive")
        self.assertEqual(scored["iou"], 0.0)
        negative = summarize_h05(pred, np.zeros_like(gt), veval, scene_type="negative")
        self.assertEqual(negative["fpr"], 0.0)
        self.assertEqual(paired_bootstrap([1., 2., 3.], draws=10, seed=0)["n"], 3)
        from aplus_v2.baseline import largest_component_pp
        self.assertEqual(int(largest_component_pp(np.zeros_like(gt), veval).sum()), 0)

    def test_v28_h05_empty_reference_contract(self):
        from aplus_v2.metrics import metrics_from_confusion
        both_empty = metrics_from_confusion({"tp": 0, "fp": 0, "fn": 0, "tn": 5, "n": 5})
        self.assertTrue(all(np.isnan(both_empty[k]) for k in ("iou", "precision", "recall", "f1")))
        missed = metrics_from_confusion({"tp": 0, "fp": 0, "fn": 3, "tn": 2, "n": 5})
        self.assertEqual((missed["iou"], missed["recall"], missed["f1"]), (0, 0, 0))
        self.assertTrue(np.isnan(missed["precision"]))
        false_alarm = metrics_from_confusion({"tp": 0, "fp": 2, "fn": 0, "tn": 3, "n": 5})
        self.assertEqual((false_alarm["iou"], false_alarm["precision"], false_alarm["f1"]), (0, 0, 0))
        self.assertTrue(np.isnan(false_alarm["recall"]))
        pred = np.array([1, 0, 0, 0, 0], dtype=bool)
        gt = np.zeros(5, dtype=bool)
        veval = np.ones(5, dtype=bool)
        h05 = summarize_h05(pred, gt, veval, scene_type="positive")
        self.assertEqual((h05["iou"], h05["precision"], h05["f1"]), (0, 0, 0))
        self.assertTrue(np.isnan(h05["recall"]))

    def test_v28_main_manifest_road_split_and_fold_plan(self):
        rows = []
        for i in range(10):
            for kind in ("positive", "negative"):
                rows.append({"session_id":f"S{i}_{kind}", "scene_id":f"X{i}_{kind}", "road_id":f"R{i}",
                             "scene_type":kind, "split":"development", "role":"main"})
        rows.append({"session_id":"excluded", "scene_id":"excluded", "road_id":"RX",
                     "scene_type":"positive", "split":"development", "role":"excluded"})
        folds = stratified_group_folds(rows, seed=0, n_splits=5)
        self.assertEqual(len(folds), 5)
        self.assertEqual(len({road for f in folds for road in f["validation_road_ids"]}), 10)
        self.assertNotIn("excluded", {sid for fold in folds for sid in fold["validation_scene_ids"]})
        rows[0]["split"] = "test"
        rows[0]["road_id"] = rows[1]["road_id"]
        status = main_allocation_status(rows)
        self.assertIn("R0", status["road_split_conflicts"])

    def test_v28_d6_prefixes_have_exclusive_losses_and_no_sigma_exclusion(self):
        frames = np.array([[[1000, 0], [2000, 1000]]] * 5, dtype=np.uint16)
        labels = np.array([[1, 1], [1, 0]], dtype=bool)
        active = np.ones_like(labels)
        geom = np.ones((2, 2), dtype=bool)
        out = audit_d6_prefixes(frames, labels, unit="mm", active_mask=active,
                                vdepth_params={"margin_l":0,"margin_r":0,"margin_t":0,"margin_b":0,
                                               "zmed_box_xyxy":[0,0,0,0],"min_depth_m":.05,"max_depth_m":3.,
                                               "band_near_m":.2,"band_far_m":.15},
                                geometry_masks=[geom], prefixes=(5, 10))
        self.assertEqual([r["frames"] for r in out], [5])
        row = out[0]
        self.assertEqual(row["n_positive_veval"] + sum(row["losses"].values()), row["n_positive_initial"])
        self.assertEqual(row["losses"]["outside_active_area"], 0)
        self.assertEqual(row["losses"]["invalid_depth"], 1)
        self.assertEqual(row["losses"]["outside_depth_range"], 1)
        self.assertIn("positive", row["sigma_z_by_class_mm"])

    def test_v28_d6_uses_prefix_specific_geometry_and_reports_temporal_visuals(self):
        frames = np.full((10, 8, 8), 1000, dtype=np.uint16)
        frames[5:, 2:6, 2:6] = 1020
        labels = np.zeros((8, 8), dtype=bool); labels[2:6, 2:6] = True
        active = np.ones_like(labels)
        g5 = np.ones_like(labels); g10 = np.ones_like(labels); g10[2, 2] = False
        out = audit_d6_prefixes(frames, labels, unit="mm", active_mask=active,
                                vdepth_params={"margin_l":0,"margin_r":0,"margin_t":0,"margin_b":0,
                                               "zmed_box_xyxy":[0,7,0,7],"min_depth_m":.05,"max_depth_m":3.,
                                               "band_near_m":.2,"band_far_m":.15},
                                geometry_masks_by_prefix={5: [g5], 10: [g10]},
                                prefixes=(5, 10), edge_width_px=1, include_visual_maps=True)
        self.assertEqual([row["n_positive_veval"] for row in out], [16, 15])
        self.assertEqual(out[1]["losses"]["unsupported_geometry"], 1)
        self.assertAlmostEqual(out[1]["median_depth_stability_mm"]["p95_abs_change_mm"], 10.0)
        self.assertGreater(out[1]["sigma_z_by_region_mm"]["edge"]["n"], 0)
        self.assertGreater(out[1]["sigma_z_by_region_mm"]["interior"]["n"], 0)
        self.assertIn("positive_veval", out[1]["visual_maps"])
        with tempfile.TemporaryDirectory() as td:
            names = render_d6_visuals(out, Path(td))
            self.assertEqual(len(names), 3)
            self.assertTrue(all((Path(td) / name).read_text(encoding="utf-8").startswith("<svg")
                                for name in names))
            self.assertTrue(all((Path(td) / name).read_text(encoding="utf-8").startswith("<svg")
                                for name in names))

    def test_v28_c14_is_advisory_and_limits_are_pending_until_set(self):
        from aplus_v2.qc import c14_plane_status
        plane = {"ok": True, "inlier_ratio": .8, "plane_rms_mm": 2.0,
                 **{f"refit2_support_{side}": 30 for side in ("left", "right", "top", "bottom")}}
        self.assertEqual(c14_plane_status(plane)["status"], "unassessed")
        self.assertEqual(c14_plane_status(plane, {"inlier_ratio_min": .5, "plane_rms_mm_max": 5,
                                                  "side_support_min": 20})["status"], "ok")
        warning = c14_plane_status(plane, {"inlier_ratio_min": .9,
                                           "plane_rms_mm_max": 5, "side_support_min": 20})
        self.assertEqual(warning["status"], "warning")
        self.assertEqual(c14_plane_status({"ok": False, "reason": "ransac_failed"})["status"], "failed")

    def test_v28_fixed_weight_objective_gradient_without_optimizer(self):
        from aplus_v2.modeling import objective, sigmoid
        x = np.array([[1., 2.], [2., 1.], [1., -1.]])
        y = np.array([1., 0., 1.]); w = np.array([.3, -.2, .7])
        design = np.column_stack((np.ones(len(x)), x))
        p = sigmoid(design @ w)
        analytic = design.T @ (p - y) / len(y) + np.array([0., .01*w[1], .01*w[2]])
        eps = 1e-6
        numeric = np.array([(objective(w + np.eye(3)[i]*eps, design, y, .01) -
                             objective(w - np.eye(3)[i]*eps, design, y, .01))/(2*eps) for i in range(3)])
        np.testing.assert_allclose(analytic, numeric, atol=1e-7)

    def test_v28_config_and_example_bundle_stay_locked(self):
        from aplus_v2.reporting import FEATURE_ORDERS, validate_model_bundle
        cfg = default_config("main_pending")
        self.assertEqual(validate_config(cfg), [])
        self.assertEqual(len(cfg["thresholds"]["baseline_t_hole_mm"]), 19)
        self.assertEqual(len(cfg["thresholds"]["model_sensitivity_hundredths"]), 26)
        self.assertEqual(cfg["evaluation"]["paired_unit"], "hole_id")
        self.assertEqual(cfg["evaluation"]["validation_group"], "road_id")
        self.assertEqual(cfg["evaluation"]["contrasts_pp"]["RQ1"], [])
        self.assertEqual(cfg["evaluation"]["contrasts_pp"]["RQ2"], ["M2-M1", "M4-M3", "M3-M1", "M4-M2"])
        self.assertEqual(cfg["qc"]["b02_frame_prefixes"], [5, 10, 15, 20, 27, 30])
        example = {"methodology_version":28,"is_example":True,"status":"untrained","models":{}}
        self.assertIn("bundle_example_or_marker_missing", validate_model_bundle(example))
        tau_bundle = {"is_example": False, "status": "ready", "methodology_version": 28, "run_id": "x",
                      "software_versions": {"x": "1"}, "geometry": {"x": 1},
                      "preprocessing": {"x": 1}, "postprocessing": {"x": 1},
                      "baseline": {"threshold_mm": 5, "operator": ">"},
                      "main_probability_threshold": .5, "probability_operator": ">=",
                      "models": {m: {"feature_order": order, "mean": [0.] * len(order),
                                     "scale": [1.] * len(order), "weights": [0.] * len(order),
                                     "intercept": 0., "imputation_sigma_z_mm": 0. if m in {"M3", "M4"} else None,
                                     "sensitivity_threshold": "bad"}
                                 for m, order in FEATURE_ORDERS.items()}}
        self.assertTrue(any("sensitivity_threshold_invalid" in e for e in validate_model_bundle(tau_bundle)))

    def test_e2_is_a_distinct_preflight_only_profile(self):
        from aplus_v2.runner import _rows_for_preflight
        from aplus_v2.manifest import active_groups
        cfg = default_config("e2_pretest")
        self.assertEqual(validate_config(cfg), [])
        row = {"session_id": "E2A", "physical_hole_id": "", "identity_verified": "false",
               "role": "pretest", "primary_session": "true", "unit": "pretest",
               "path_rel": "e2/E2A", "frames_actual": "30", "depth_unit": "mm",
               "label_version": "pretest", "calibration_source": "K.npy", "status": "pretest"}
        self.assertEqual(validate_manifest([row], "e2_pretest"), [])
        self.assertEqual(active_groups([row], "e2_pretest"), {"E2::E2A": ["E2A"]})
        self.assertEqual([x["session_id"] for x in _rows_for_preflight([row], "e2_pretest")], ["E2A"])

    def test_config_and_18_candidates(self):
        cfg = default_config("pilot_diagnostic_session")
        self.assertEqual(validate_config(cfg), [])
        self.assertEqual(len(candidates(cfg)), 18)
        p = {"group_ids": [str(i) for i in range(11)]}
        n = 11
        self.assertEqual(n * (n - 1) * 18 * 4, 7920)
        self.assertEqual(n * 4, 44)

    def test_sampling_is_deterministic_stratified_and_unique(self):
        y = np.array([1] * 20 + [0] * 80, dtype=np.uint8)
        a = stratified_sample_indices(np.ones(100, bool), y, max_n=20)
        b = stratified_sample_indices(np.ones(100, bool), y, max_n=20)
        self.assertEqual(a["n_pos"], 4)
        self.assertEqual(a["n_neg"], 16)
        self.assertEqual(indices_hash(a["idx"]), indices_hash(b["idx"]))
        self.assertEqual(len(np.unique(a["idx"])), 20)

    def test_nested_splits_test_each_group_once_and_do_not_leak(self):
        groups = ["H3", "H1", "H2"]
        splits = all_nested_splits(groups)
        self.assertTrue(verify_each_group_tested_once(groups, splits))
        for split in splits:
            test = split["outer"]["test_group"]
            self.assertNotIn(test, split["outer"]["train_groups"])
            for inner in split["inner"]:
                self.assertNotIn(test, inner["train_groups"])
                self.assertNotEqual(test, inner["val_group"])

    def test_manifest_session_proxy_groups_known_repeats_and_excludes_rows(self):
        rows = [
            {"session_id": "S1", "physical_hole_id": "UNKNOWN_S1", "identity_verified": "false", "role": "pilot", "primary_session": "true", "unit": "session_proxy", "path_rel": "a", "frames_actual": "30", "depth_unit": "mm", "label_version": "old", "calibration_source": "K.npy", "status": "ok"},
            {"session_id": "S2", "physical_hole_id": "PHYS_A", "identity_verified": "true", "role": "pilot", "primary_session": "true", "unit": "session_proxy", "path_rel": "b", "frames_actual": "27", "depth_unit": "mm", "label_version": "old", "calibration_source": "K.npy", "status": "ok"},
            {"session_id": "S3", "physical_hole_id": "PHYS_A", "identity_verified": "true", "role": "pilot", "primary_session": "false", "unit": "session_proxy", "path_rel": "c", "frames_actual": "27", "depth_unit": "mm", "label_version": "old", "calibration_source": "K.npy", "status": "repeat"},
            {"session_id": "SX", "physical_hole_id": "PHYS_X", "identity_verified": "true", "role": "excluded", "primary_session": "false", "unit": "session_proxy", "path_rel": "x", "frames_actual": "27", "depth_unit": "mm", "label_version": "old", "calibration_source": "K.npy", "status": "excluded"},
        ]
        groups = active_groups(rows, "pilot_diagnostic_session")
        self.assertEqual(groups, {"PHYS_A": ["S2", "S3"], "S1": ["S1"]})
        self.assertEqual(validate_manifest(rows, "pilot_diagnostic_session"), [])

    def test_main_activation_stays_blocked_below_minimum(self):
        row = {"session_id": "H1", "physical_hole_id": "UNKNOWN_H1", "identity_verified": "false", "role": "main", "primary_session": "true", "unit": "hole", "path_rel": "H1", "frames_actual": "30", "depth_unit": "mm", "label_version": "main", "calibration_source": "K.npy", "status": "planned"}
        errors = validate_manifest([row], "main_pending")
        self.assertTrue(errors)
        self.assertTrue(check_main_activation([row]))

    def test_manifest_rejects_duplicate_id_and_wrong_a3_frame_count(self):
        from aplus_v2.manifest import read_manifest
        template = Path(__file__).parents[1] / "templates" / "manifest_template.csv"
        rows = read_manifest(template)
        duplicate = [dict(row) for row in rows]
        duplicate[1]["session_id"] = duplicate[0]["session_id"]
        self.assertTrue(any("duplicate_session_id" in e for e in validate_manifest(duplicate, "pilot_diagnostic_session")))
        wrong_frames = [dict(row) for row in rows]
        wrong_frames[0]["frames_actual"] = "29"
        self.assertTrue(any("frames_mismatch_a3_audit" in e for e in validate_manifest(wrong_frames, "pilot_diagnostic_session")))

    def test_excluded_role_does_not_enter_group_count(self):
        rows = [{"session_id": "A", "physical_hole_id": "UNKNOWN_A", "role": "pilot"},
                {"session_id": "X", "physical_hole_id": "UNKNOWN_X", "role": "excluded"}]
        groups = active_groups(rows, "pilot_diagnostic_session")
        self.assertEqual(groups, {"A": ["A"]})

    def test_invalid_profile_config_is_rejected(self):
        cfg = default_config("pilot_diagnostic_session")
        cfg["profile"] = "pilot_guess"
        self.assertTrue(any("invalid:profile" == e for e in validate_config(cfg)))

    def test_stack_statistics_support_and_population_sigma(self):
        stack = np.array([[[1000, 1000]], [[2000, 0]], [[3000, 0]], [[4000, 0]], [[5000, 0]]], dtype=np.uint16)
        out = stack_statistics(stack, unit="mm", row_block=1)
        self.assertEqual(out["support_min"], 3)
        self.assertEqual(float(out["median_mm"][0, 0]), 3000.0)
        self.assertAlmostEqual(float(out["sigma_z_mm"][0, 0]), np.std([1000, 2000, 3000, 4000, 5000], ddof=0), delta=1e-3)
        self.assertTrue(np.isnan(out["sigma_z_mm"][0, 1]))

    def test_vdepth_veval_intersection_keeps_sigma_missing(self):
        depth_mm = np.full((12, 12), 700.0, dtype=np.float32)
        params = {"margin_l": 1, "margin_r": 1, "margin_t": 1, "margin_b": 1,
                  "band_near_m": .1, "band_far_m": .1, "zmed_box_xyxy": [2, 9, 2, 9],
                  "min_depth_m": .05, "max_depth_m": 3.0}
        vdepth = build_vdepth(depth_mm, params=params)["mask"]
        m1 = np.ones_like(vdepth); m2 = np.ones_like(vdepth); m2[5, 5] = False
        veval = build_veval(vdepth, [m1, m2])
        self.assertFalse(veval[5, 5])
        self.assertTrue(veval[4, 4])

    def test_local_feature_masks_are_finite_on_synthetic_grid(self):
        yy, xx = np.mgrid[:9, :9]
        z = 1.0 + 0.001 * xx + 0.002 * yy
        xyz = np.stack(((xx - 4) * z / 100.0, (yy - 4) * z / 100.0, z), axis=-1)
        out = compute_local_features(xyz, np.ones((9, 9), bool), [0, 0, -1], 1.0,
                                     window_px=5, min_valid_points_abs=9, chunk_size=17)
        self.assertTrue(out["geom_valid"].any())
        self.assertTrue(np.isfinite(out["theta_deg"][out["geom_valid"]]).all())
        self.assertTrue(np.isfinite(out["kappa"][out["geom_valid"]]).all())
        self.assertTrue(np.isfinite(out["R_mm"][out["geom_valid"]]).all())

    def test_b2_excludes_center_only_for_initial_points_and_refit_is_global(self):
        yy, xx = np.mgrid[:3, :3]
        grid = np.stack((xx.astype(float), yy.astype(float), np.ones((3, 3))), axis=-1)
        valid = np.ones((3, 3), bool)
        peripheral = select_plane_candidate_points(grid, valid, (1, 1, 1, 1))
        self.assertEqual(len(peripheral), 8)
        chosen = global_refit_selection_mask(grid, valid, [0, 0, 1], -1.0, residual_mm=5)
        self.assertEqual(int(chosen.sum()), 9)
        self.assertTrue(chosen[1, 1])

    def test_confusion_empty_prediction_and_ap_tied_scores(self):
        gt = np.array([1, 1, 0, 0], dtype=bool)
        pred = np.zeros(4, dtype=bool)
        m = score_binary(pred, gt, np.ones(4, bool))
        self.assertEqual(m["iou"], 0.0)
        self.assertEqual(m["f1"], 0.0)
        self.assertEqual(m["recall"], 0.0)
        self.assertTrue(np.isnan(m["precision"]))
        ap = average_precision_continuous(np.ones(4), gt, np.ones(4, bool))
        self.assertEqual(ap, 0.5)

    def test_baseline_uses_eight_connectivity_largest_component_and_eval_mask(self):
        from aplus_v2.baseline import baseline_depth_mask, baseline_depth_raw
        h = np.zeros((5, 5), dtype=np.float32)
        h[0, 0] = .010
        h[2, 2] = h[3, 3] = .010
        ev = np.ones((5, 5), dtype=bool)
        ev[4, 4] = False
        pred = baseline_depth_mask(h, ev, 5)
        self.assertTrue(pred[2, 2])
        self.assertFalse(pred[0, 0])
        self.assertFalse(pred[4, 4])
        raw = baseline_depth_raw(h, ev, 5)
        self.assertTrue(raw[0, 0])
        self.assertTrue(raw[2, 2])
        self.assertFalse(raw[4, 4])

    def test_execution_guard_blocks_before_manifest_io(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = default_config("pilot_diagnostic_session")
            cfg.update({"run_id": "guard-test", "manifest": "does-not-exist.csv"})
            cfg["paths"]["output_root"] = "out"
            cfg["safety"]["allow_training"] = False
            cp = root / "config.json"
            cp.write_text(json.dumps(cfg), encoding="utf-8")
            token = f"{MODE_TOKENS['one-fold']}:{cfg['profile']}:{cfg['run_id']}"
            with self.assertRaises(PermissionError):
                cmd_execute(str(cp), repo_root=str(root), mode="one-fold", execute=True,
                            confirm_training=token, group_id="S1")
            self.assertFalse((root / "out").exists())

    def test_main_legacy_fold_mode_is_blocked_before_manifest_io(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = default_config("main_pending")
            cfg["run_id"] = "main-guard"
            cfg["manifest"] = "missing-manifest.csv"
            cfg["features"]["main_vdepth"] = {"approved_fixture_only": True}
            for key in cfg["qc"]["main_pretest_approvals"]:
                cfg["qc"]["main_pretest_approvals"][key] = True
            cfg["safety"]["allow_training"] = True
            cp = root / "config.json"
            cp.write_text(json.dumps(cfg), encoding="utf-8")
            token = f"{MODE_TOKENS['one-fold']}:{cfg['profile']}:{cfg['run_id']}"
            with self.assertRaisesRegex(SafetyBlock, "main_profile_requires_main_experiment_mode"):
                cmd_execute(str(cp), repo_root=str(root), mode="one-fold", execute=True,
                            confirm_training=token, group_id="fold-1")

    def test_main_experiment_mode_stops_on_missing_manifest_without_training(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = default_config("main_pending")
            cfg["run_id"] = "main-safe-guard"
            cfg["manifest"] = "missing-manifest.csv"
            cfg["features"]["main_vdepth"] = {"approved_fixture_only": True}
            for key in cfg["qc"]["main_pretest_approvals"]:
                cfg["qc"]["main_pretest_approvals"][key] = True
            cfg["safety"]["allow_training"] = True
            cp = root / "config.json"
            cp.write_text(json.dumps(cfg), encoding="utf-8")
            token = f"{MODE_TOKENS['main-experiment']}:{cfg['profile']}:{cfg['run_id']}"
            with self.assertRaisesRegex(SafetyBlock, "manifest_invalid"):
                cmd_execute(str(cp), repo_root=str(root), mode="main-experiment", execute=True,
                            confirm_training=token)
            self.assertFalse((root / "output" / "main_pending" / cfg["run_id"]).exists())

    def test_main_preflight_scope_excludes_held_out_test_rows(self):
        from aplus_v2.runner import _rows_for_preflight
        rows = [{"session_id": "D1", "role": "main", "split": "development"},
                {"session_id": "T1", "role": "main", "split": "test"}]
        self.assertEqual([row["session_id"] for row in _rows_for_preflight(rows, "main_pending")], ["D1"])

    def test_fit_and_predict_public_entrypoints_require_permit(self):
        from aplus_v2.modeling import fit_logistic_irls, predict_proba
        with self.assertRaises(PermissionError):
            fit_logistic_irls(np.empty((0, 1)), np.empty(0))
        with self.assertRaises(PermissionError):
            predict_proba(np.empty((0, 1)), {})
        with self.assertRaises(PermissionError):
            require_permit(None, {"one-fold"})

    def test_header_only_preflight_on_tiny_synthetic_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); folder = root / "S1"; folder.mkdir()
            np.save(folder / "depth_frames.npy", np.ones((3, 720, 1280), dtype=np.uint16))
            np.save(folder / "K.npy", np.eye(3, dtype=np.float32))
            np.save(folder / "labels_gt.npy", np.zeros((720, 1280), dtype=np.uint8))
            (folder / "meta.json").write_text(json.dumps({"frames": 3, "size": [1280, 720]}), encoding="utf-8")
            self.assertEqual(npy_header(folder / "depth_frames.npy")["shape"], (3, 720, 1280))
            row = {"session_id": "S1", "path_rel": "S1", "frames_actual": "3", "depth_unit": "mm", "role": "pilot"}
            check = preflight_inputs([row], root)
            self.assertTrue(check["ok"], check["missing_or_invalid"])

    def test_main_preflight_requires_rgb_and_registration_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); folder = root / "S1"; folder.mkdir()
            np.save(folder / "depth_frames.npy", np.ones((3, 720, 1280), dtype=np.uint16))
            np.save(folder / "K.npy", np.eye(3, dtype=np.float32))
            np.save(folder / "labels_gt.npy", np.zeros((720, 1280), dtype=np.uint8))
            meta = {"frames": 3, "size": [1280, 720], "socket": "RGB",
                    "fx": 1., "fy": 1., "cx": 0., "cy": 0.}
            (folder / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
            row = {"session_id": "S1", "path_rel": "S1", "frames_actual": "3",
                   "depth_unit": "mm", "role": "main"}
            check = preflight_inputs([row], root)
            self.assertIn("S1:missing:rgb.png", check["missing_or_invalid"])
            (folder / "rgb.png").write_bytes(b"header-not-inspected")
            self.assertTrue(preflight_inputs([row], root)["ok"])

    def test_data_packager_allowlist_preview_only(self):
        from aplus_v2.tools.package_data import build_plan, manifest_bytes
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); folder = root / "S1"; folder.mkdir()
            for name in ("depth_frames.npy", "K.npy", "labels_gt.npy"):
                (folder / name).write_bytes(b"synthetic-placeholder")
            (folder / "meta.json").write_text("{}", encoding="utf-8")
            manifest = root / "manifest.csv"
            manifest.write_text("session_id,role,path_rel\nS1,pilot,S1\n", encoding="utf-8")
            plan = build_plan(root, manifest)
            self.assertEqual({Path(member).name for _, member in plan["entries"]},
                             {"depth_frames.npy", "K.npy", "labels_gt.npy", "meta.json"})
            self.assertEqual(plan["rows"][0]["path_rel"], "sessions/S1")
            self.assertIn(b"sessions/S1", manifest_bytes(plan))
            self.assertFalse((root / "data.zip").exists())

    def test_production_fold_controller_with_all_heavy_deps_replaced(self):
        calls = {"fit": 0, "predict": 0, "groups": set()}
        y = np.array([0, 1, 0, 1], dtype=np.uint8)
        X = np.array([[2, 1, .1, 1, 2], [4, 2, .2, 2, 3],
                      [6, 3, .3, 3, np.nan], [8, 4, .4, 4, 5]], dtype=np.float32)
        def fetch(gid, candidate):
            calls["groups"].add(gid)
            return X.copy(), y.copy()
        def sample(labels, *, max_points, seed, group_id):
            idx = np.arange(len(labels), dtype=np.int64)
            return {"idx": idx, "hash": hashlib.sha256(idx.tobytes()).hexdigest()}
        def fake_fit(a, labels, *, alpha, permit):
            calls["fit"] += 1
            return {"constant": .5}
        def fake_predict(a, model, *, permit):
            calls["predict"] += 1
            return np.array([.9, .8, .2, .1])[:len(a)]
        def fake_baseline(h, mask, threshold):
            return (np.asarray(h) > threshold) & np.asarray(mask, bool)
        def fake_score(*, y_val, scores):
            return score_binary(np.asarray(scores) >= .5, np.asarray(y_val, bool), np.ones(len(y_val), bool))
        deps = PipelineDependencies(fetch, sample, fake_fit, fake_predict, fake_baseline, fake_score)
        cfg = {"candidate_list": candidates(default_config("pilot_diagnostic_session")),
               "baseline_thresholds": list(range(2, 11)), "max_points": 10, "seed": 0,
               "group_unit": "session_proxy"}
        with tempfile.TemporaryDirectory() as td:
            result = run_outer_fold_controller(groups={"S1": ["S1"], "S2": ["S2"], "S3": ["S3"]},
                                               test_group="S3", config=cfg, group_data=fetch,
                                               output_dir=Path(td), deps=deps, permit=None, selection_approved=True)
            self.assertEqual(result["selected_candidate"], {"window_px": 21, "voxel_mm": 2, "ransac_inlier_mm": 3})
            self.assertEqual(result["baseline_threshold_mm"], 3)
            self.assertNotIn("S3", result["outer_train_groups"])
            self.assertEqual(calls["fit"], 148)
            self.assertEqual(calls["predict"], 148)
            self.assertEqual(len(result["candidate_scores"]), 18)
            self.assertEqual(len(result["baseline_inner_scores"]), 9)
            self.assertEqual(result["state"], "done")
            self.assertTrue((Path(td) / "predictions.npz").is_file())
            with np.load(Path(td) / "predictions.npz", allow_pickle=False) as pred:
                self.assertEqual(pred["y"].tolist(), y.tolist())
                self.assertEqual(pred["prob_M4"].shape, (4,))

    def test_aggregate_contrasts_include_iou_and_f1(self):
        records = {}
        values = {"G1": (.5, .4), "G2": (.6, .6)}
        for gid, (a, b) in values.items():
            models = {}
            for name, iou, f1 in (("M1", b, b), ("M2", a, a), ("M3", b, b), ("M4", a, a), ("baseline", b, b)):
                models[name] = {"iou": iou, "f1": f1, "precision": .5, "recall": .5, "ap": .5}
            records[gid] = {"metrics": models}
        out = aggregate_records(records, ["G1", "G2"])
        self.assertEqual(out["contrasts"]["M2-M1"]["iou"]["up"], 1)
        self.assertEqual(out["contrasts"]["M2-M1"]["f1"]["tie"], 1)
        with self.assertRaises(ValueError):
            aggregate_records({"G1": records["G1"]}, ["G1", "G2"])

    def test_atomic_fold_checkpoint_integrity(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); fd = root / "folds" / "S1"; fd.mkdir(parents=True)
            pred = fd / "predictions.npz"
            atomic_npz(pred, y=np.array([0, 1], dtype=np.uint8), baseline_pred=np.array([0, 1], dtype=np.uint8),
                       **{f"prob_M{i}": np.array([.2, .8]) for i in range(1, 5)})
            record = {"state": "done", "group_id": "S1", "predictions_file": pred.name,
                      "predictions_sha256": sha256_file(pred)}
            atomic_write_json(fd / "result.json", record)
            self.assertEqual(_verify_fold(root, "S1")["state"], "done")
            pred.write_bytes(b"corrupt")
            with self.assertRaises(SafetyBlock):
                _verify_fold(root, "S1")

    def test_resume_rejects_fold_identity_mismatch(self):
        cfg = default_config("pilot_diagnostic_session")
        rows = [{"session_id": "S1", "role": "pilot"}]
        with self.assertRaises(SafetyBlock):
            _verify_fold_identity({"profile": "pilot_existing", "run_id": cfg["run_id"]}, cfg, rows, "S1", {"S1": ["S1"]})

    def test_run_id_collision_refuses_incompatible_resume(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = default_config("pilot_diagnostic_session")
            cfg["run_id"] = "same-run"
            run_dir = Path(td) / "same-run"
            run_dir.mkdir()
            (run_dir / "run_meta.json").write_text(json.dumps({"run_id": "different-run"}), encoding="utf-8")
            with self.assertRaises(SafetyBlock):
                _validate_run_identity(run_dir, cfg, [{"session_id": "S1", "role": "pilot"}])

    def test_verified_checkpoint_can_be_copied_for_resume_without_fitting(self):
        from aplus_v2.manifest import manifest_fingerprint
        with tempfile.TemporaryDirectory() as td:
            base = Path(td); source = base / "old"; target = base / "new"
            source.mkdir(); target.mkdir()
            cfg = default_config("pilot_diagnostic_session"); cfg["run_id"] = "resume-fixture"
            rows = [{"session_id": "S1", "role": "pilot"}]
            manifest_hash = manifest_fingerprint(rows)
            run_meta = {"profile": cfg["profile"], "run_id": cfg["run_id"],
                        "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                        "manifest_fingerprint": manifest_hash,
                        "execution_fingerprint": _execution_fingerprint(cfg),
                        "feature_version": FEATURES_VERSION,
                        "code_fingerprint": _code_fingerprint()}
            (source / "run_meta.json").write_text(json.dumps(run_meta), encoding="utf-8")
            fold = source / "folds" / "S1"; fold.mkdir(parents=True)
            pred = fold / "predictions.npz"
            atomic_npz(pred, y=np.array([0, 1], dtype=np.uint8), baseline_pred=np.array([0, 1], dtype=np.uint8),
                       **{f"prob_M{i}": np.array([.2, .8]) for i in range(1, 5)})
            record = {"state": "done", "predictions_file": pred.name,
                      "group_id": "S1", "outer_train_groups": [],
                      "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                      "active_group_ids": ["S1"], "split_unit": "session_proxy",
                      "seed": int(cfg["seed"]), "sampling_algorithm": cfg["sampling"]["algorithm"],
                      "sampling_max_points": int(cfg["sampling"]["max_points_per_hole"]),
                      "predictions_sha256": sha256_file(pred),
                      "manifest_fingerprint": manifest_hash,
                      "config_fingerprint": _execution_fingerprint(cfg)}
            atomic_write_json(fold / "result.json", record)
            imported = _import_source_folds(source, target, cfg, rows, {"S1": ["S1"]})
            self.assertEqual(imported, ["S1"])
            self.assertEqual(_verify_fold(target, "S1")["state"], "done")


if __name__ == "__main__":
    unittest.main()
