from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from .config import (MODE_TOKENS, assert_execution_authorized, candidates, config_fingerprint,
                     load_config, plan_summary, safety_state, validate_config, main_parameters_ready)
from .dataio import preflight_inputs, safe_session_path
from .io_utils import atomic_write_json, load_json, sha256_file
from .manifest import (active_groups, check_main_activation, manifest_fingerprint, read_manifest,
                       MANIFEST_IDENTITY_VERSION, summarize_manifest, validate_manifest, main_allocation_status,
                       write_main_assignments)
from .splits import stratified_group_folds
from .pipeline import (FEATURES_VERSION, CandidateSpecificFailure, aggregate_records, candidate_name,
                       load_group_data, prepare_session_features, production_dependencies,
                       production_group_data, run_main_five_fold_experiment, run_outer_fold_controller)
from .security import _issue_permit


class SafetyBlock(RuntimeError):
    pass


def _package_root(config_path: str | Path, repo_root: str | Path | None) -> tuple[Path, Path]:
    cp = Path(config_path).resolve()
    if repo_root is not None:
        return cp, Path(repo_root).resolve()
    for parent in cp.parents:
        if parent.name == "aplus_v2":
            return cp, parent.parent
    raise ValueError("cannot infer CODE_ROOT from config path; pass --repo-root")


def _resolve(root: Path, value: str) -> Path:
    p = Path(value).expanduser()
    return p.resolve() if p.is_absolute() else (root / p).resolve()


def _load(config_path: str | Path, repo_root: str | Path | None = None) -> tuple[dict, Path, Path]:
    cp, root = _package_root(config_path, repo_root)
    return load_config(cp), cp, root


def _manifest(cfg: dict, root: Path, manifest_override: str | None = None) -> tuple[Path, list[dict], list[str]]:
    path_value = manifest_override if manifest_override is not None else cfg.get("manifest", "")
    path = _resolve(root, path_value)
    if not path.is_file():
        return path, [], [f"manifest:not_found:{path}"]
    rows = read_manifest(path)
    errors = validate_manifest(rows, cfg.get("profile", ""))
    configured = set(cfg.get("sessions", []))
    active = {r.get("session_id") for r in rows if r.get("role", "").lower() != "excluded"}
    if configured and configured != active:
        errors.append(f"manifest:configured_session_set_mismatch:config={sorted(configured)}:manifest={sorted(active)}")
    return path, rows, errors


def _run_dir(cfg: dict, root: Path) -> Path:
    run_id = str(cfg.get("run_id", ""))
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", run_id) or run_id in {"TBD_RUN_ID", "main_pending_TBD"}:
        raise SafetyBlock("run_id_invalid_or_placeholder")
    return _resolve(root, cfg["paths"]["output_root"]) / cfg["profile"] / run_id


def _execution_fingerprint(cfg: dict) -> str:
    stable = {k: v for k, v in cfg.items() if k != "safety"}
    stable.pop("manifest", None)
    stable["paths"] = {}
    stable["identity_contract_version"] = MANIFEST_IDENTITY_VERSION
    return config_fingerprint(stable)


def _code_fingerprint() -> str:
    package = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(package.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _method_ready(cfg: dict) -> bool:
    return bool(cfg.get("evaluation", {}).get("selection_rule_approved") and
                cfg.get("evaluation", {}).get("candidate_tiebreak_approved"))


def _protocol_ready(cfg: dict, manifest_ok: bool) -> bool:
    return bool(manifest_ok and _method_ready(cfg) and main_parameters_ready(cfg))


def _rows_for_preflight(rows: list[dict], profile: str) -> list[dict]:
    if profile == "main_pending":
        return [row for row in rows if row.get("role") == "main" and row.get("split") == "development"]
    if profile == "e2_pretest":
        return [row for row in rows if row.get("role") == "pretest"]
    return rows


def _feature_scope_rows(rows: list[dict], cfg: dict) -> list[dict]:
    active = [row for row in rows if row.get("role", "").lower() != "excluded"]
    if cfg.get("profile") == "main_pending":
        return [row for row in active if row.get("role") == "main" and row.get("split") == "development"]
    return active


def _feature_scope_groups(rows: list[dict], cfg: dict) -> dict[str, list[str]]:
    scoped = _feature_scope_rows(rows, cfg)
    if cfg.get("profile") == "main_pending":
        groups: dict[str, list[str]] = {}
        for row in scoped:
            groups.setdefault(str(row["road_id"]), []).append(str(row["session_id"]))
        return {road: sorted(sessions) for road, sessions in sorted(groups.items())}
    return active_groups(scoped, cfg["profile"])


def cmd_validate(config_path: str, repo_root: str | None = None, manifest_override: str | None = None) -> dict:
    cfg, _, root = _load(config_path, repo_root)
    ce = validate_config(cfg)
    path, rows, me = _manifest(cfg, root, manifest_override) if not ce else (None, [], ["config_invalid"])
    main_errors = check_main_activation(rows) if cfg.get("profile") == "main_pending" and not me else []
    return {"ok": not ce and not me, "config_ok": not ce, "config_errors": ce,
            "manifest_ok": not me, "manifest_errors": me, "manifest_path": str(path) if path else None,
            "manifest_summary": summarize_manifest(rows) if rows and not me else None,
            "main_activation_errors": main_errors, "method_ready": _method_ready(cfg),
            "protocol_ready": not ce and not me and not main_errors and _protocol_ready(cfg, True),
            "inputs_ok": None, "execution_authorized": False, "safety": safety_state(cfg),
            "profile": cfg.get("profile"), "run_id": cfg.get("run_id")}


def cmd_plan(config_path: str, n_groups: int | None = None, repo_root: str | None = None,
             manifest_override: str | None = None) -> dict:
    cfg, _, root = _load(config_path, repo_root)
    ce = validate_config(cfg)
    if ce:
        return {"ok": False, "config_ok": False, "config_errors": ce, "inputs_read": False}
    path, rows, me = _manifest(cfg, root, manifest_override)
    if not me:
        groups = ({road: sorted(r["session_id"] for r in rows if r.get("split") == "development" and r.get("road_id") == road)
                   for road in sorted({r.get("road_id") for r in rows if r.get("split") == "development"})}
                  if cfg["profile"] == "main_pending" else active_groups(rows, cfg["profile"]))
        plan = plan_summary(cfg, group_ids=sorted(groups))
        plan["groups"] = groups
        plan["manifest_fingerprint"] = manifest_fingerprint(rows)
        plan["manifest_path"] = str(path)
        if cfg["profile"] == "main_pending":
            allocation = main_allocation_status(rows)
            plan["main_allocation"] = allocation
            if allocation["quota_ok"] and allocation["road_separation_ok"]:
                plan["folds"] = stratified_group_folds(rows, seed=int(cfg["seed"]), n_splits=5)
                plan["fold_config"] = {"splitter": "StratifiedGroupKFold", "n_splits": 5,
                                        "stratify": "scene_type", "groups": "road_id", "seed": int(cfg["seed"])}
                try:
                    assignment_path = _run_dir(cfg, root) / "assignments.csv"
                    plan["assignments_path"] = str(write_main_assignments(rows, plan["folds"], assignment_path))
                except FileExistsError as exc:
                    raise SafetyBlock("assignments_exist_refusing_overwrite; use a new run_id") from exc
    else:
        plan = plan_summary(cfg, None, hypothetical_groups=n_groups)
        plan["manifest_path"] = str(path)
        plan["manifest_errors"] = me
        if n_groups is not None:
            plan["warning"] = "hypothetical_group_count_not_used_for_execution"
    plan.update({"ok": not me, "config_ok": True, "manifest_ok": not me,
                 "method_ready": _method_ready(cfg),
                 "protocol_ready": not me and _protocol_ready(cfg, True),
                 "inputs_read": False, "training_executed": False, "execution_authorized": False})
    return plan


def cmd_preflight(config_path: str, repo_root: str | None = None,
                  manifest_override: str | None = None) -> dict:
    cfg, _, root = _load(config_path, repo_root)
    ce = validate_config(cfg)
    if ce:
        return {"ok": False, "config_ok": False, "config_errors": ce, "inputs_ok": False}
    _, rows, me = _manifest(cfg, root, manifest_override)
    if me:
        return {"ok": False, "config_ok": True, "manifest_ok": False, "manifest_errors": me,
                "inputs_ok": False, "protocol_ready": False}
    data_root = _resolve(root, cfg["paths"]["data_root"])
    checked_rows = _rows_for_preflight(rows, cfg["profile"])
    result = preflight_inputs(checked_rows, data_root)
    method_ready = _method_ready(cfg)
    return {"ok": result["ok"], "config_ok": True, "manifest_ok": True,
            "inputs_ok": result["ok"], "method_ready": method_ready,
            "protocol_ready": result["ok"] and method_ready and main_parameters_ready(cfg), "data_root": str(data_root),
            "preflight_scope": "development_only_test_contents_not_inspected" if cfg["profile"] == "main_pending" else "active_profile_rows",
            "execution_authorized": False, **result}


def _validate_run_identity(run_dir: Path, cfg: dict, rows: list[dict]) -> dict:
    expected = {"profile": cfg["profile"], "run_id": cfg["run_id"],
                "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                "manifest_fingerprint": manifest_fingerprint(rows),
                "execution_fingerprint": _execution_fingerprint(cfg), "feature_version": FEATURES_VERSION,
                "code_fingerprint": _code_fingerprint()}
    meta = run_dir / "run_meta.json"
    if run_dir.exists():
        if not meta.is_file():
            raise SafetyBlock("run_id_collision_without_metadata_refusing_overwrite")
        current = load_json(meta)
        mismatch = [k for k, v in expected.items() if current.get(k) != v]
        if mismatch:
            raise SafetyBlock("run_resume_incompatible:" + ",".join(mismatch))
        return current
    run_dir.mkdir(parents=True, exist_ok=False)
    current = {**expected, "state": "created", "training_executed": False, "inference_executed": False}
    atomic_write_json(meta, current)
    return current


def _verify_fold(run_dir: Path, gid: str) -> dict | None:
    path = run_dir / "folds" / gid / "result.json"
    if not path.is_file():
        return None
    record = load_json(path)
    if record.get("predictions_file") != "predictions.npz":
        raise SafetyBlock(f"fold_checkpoint_predictions_path_invalid:{gid}")
    pred_path = path.parent / record["predictions_file"]
    if record.get("state") != "done" or not pred_path.is_file():
        raise SafetyBlock(f"fold_checkpoint_invalid:{gid}")
    if sha256_file(pred_path) != record.get("predictions_sha256"):
        raise SafetyBlock(f"fold_checkpoint_checksum_mismatch:{gid}")
    try:
        with np.load(pred_path, allow_pickle=False) as predictions:
            required = {"y", "baseline_pred", "prob_M1", "prob_M2", "prob_M3", "prob_M4"}
            if not required.issubset(predictions.files):
                raise SafetyBlock(f"fold_predictions_fields_invalid:{gid}")
            y = np.asarray(predictions["y"])
            base = np.asarray(predictions["baseline_pred"])
            probs = [np.asarray(predictions[f"prob_M{i}"]) for i in range(1, 5)]
            if y.ndim != 1 or base.shape != y.shape or not np.isin(y, (0, 1)).all() or not np.isin(base, (0, 1)).all():
                raise SafetyBlock(f"fold_predictions_labels_invalid:{gid}")
            if any(p.shape != y.shape or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)) for p in probs):
                raise SafetyBlock(f"fold_predictions_probabilities_invalid:{gid}")
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile) as exc:
        raise SafetyBlock(f"fold_predictions_npz_invalid:{gid}:{type(exc).__name__}") from exc
    return record


def _verify_fold_identity(record: dict, cfg: dict, rows: list[dict], gid: str, groups: dict) -> None:
    expected = {"profile": cfg["profile"], "run_id": cfg["run_id"],
                "group_id": gid,
                "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                "manifest_fingerprint": manifest_fingerprint(rows),
                "config_fingerprint": _execution_fingerprint(cfg),
                "code_fingerprint": _code_fingerprint(), "features_version": FEATURES_VERSION,
                "active_group_ids": sorted(groups), "seed": int(cfg["seed"]),
                "sampling_algorithm": cfg["sampling"]["algorithm"],
                "sampling_max_points": int(cfg["sampling"]["max_points_per_hole"]),
                "split_unit": "session_proxy" if cfg["profile"] == "pilot_diagnostic_session" else "physical_hole"}
    mismatch = [k for k, value in expected.items() if record.get(k) != value]
    if sorted(record.get("outer_train_groups", [])) != sorted(g for g in groups if g != gid):
        mismatch.append("outer_train_groups")
    if set(groups) != set(active_groups(rows, cfg["profile"])):
        mismatch.append("active_group_set")
    if mismatch:
        raise SafetyBlock("fold_checkpoint_incompatible:" + ",".join(mismatch))


def _checkpoint_source(cfg: dict, root: Path) -> Path | None:
    value = str(cfg.get("paths", {}).get("checkpoint_source", "") or "").strip()
    if not value:
        return None
    source = _resolve(root, value)
    if not source.is_dir():
        raise SafetyBlock(f"checkpoint_source_missing:{source}")
    return source


def _feature_cache_source(cfg: dict, root: Path) -> Path | None:
    value = str(cfg.get("paths", {}).get("feature_cache_source", "") or "").strip()
    if not value:
        return _checkpoint_source(cfg, root)
    source = _resolve(root, value)
    if not source.is_dir():
        raise SafetyBlock(f"feature_cache_source_missing:{source}")
    return source


def _validate_source(source: Path, cfg: dict, rows: list[dict]) -> dict:
    meta_path = source / "run_meta.json"
    if not meta_path.is_file():
        raise SafetyBlock("checkpoint_source_missing_run_meta")
    meta = load_json(meta_path)
    if meta.get("identity_contract_version") != MANIFEST_IDENTITY_VERSION:
        raise SafetyBlock("checkpoint_source_identity_contract_unsupported")
    required = {"profile": cfg["profile"], "run_id": cfg["run_id"],
                "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                "manifest_fingerprint": manifest_fingerprint(rows),
                "execution_fingerprint": _execution_fingerprint(cfg), "feature_version": FEATURES_VERSION,
                "code_fingerprint": _code_fingerprint()}
    mismatch = [k for k, v in required.items() if meta.get(k) != v]
    if mismatch:
        raise SafetyBlock("checkpoint_source_incompatible:" + ",".join(mismatch))
    return meta


def _available_features_root(run_dir: Path, cfg: dict, root: Path, rows: list[dict]) -> Path:
    current = run_dir / "feature_manifest.json"
    if current.is_file() and load_json(current).get("state") == "complete":
        _verify_feature_tree(run_dir / "features", cfg, rows, load_json(current))
        return run_dir / "features"
    source = _feature_cache_source(cfg, root)
    if source is not None:
        _validate_source(source, cfg, rows)
        idx = source / "feature_manifest.json"
        if idx.is_file():
            data = load_json(idx)
            if (data.get("state") == "complete" and
                    data.get("manifest_fingerprint") == manifest_fingerprint(rows) and
                    data.get("config_fingerprint") == _execution_fingerprint(cfg)):
                _verify_feature_tree(source / "features", cfg, rows, data)
                return source / "features"
    raise SafetyBlock("complete_compatible_feature_cache_required; run prepare-features first")


def _verify_feature_tree(features_root: Path, cfg: dict, rows: list[dict], index: dict) -> None:
    scoped_rows = _feature_scope_rows(rows, cfg)
    expected_sessions = [r["session_id"] for r in scoped_rows]
    expected_groups = _feature_scope_groups(rows, cfg)
    if sorted(index.get("sessions", [])) != sorted(expected_sessions):
        raise SafetyBlock("feature_index_session_set_mismatch")
    if index.get("groups") != expected_groups:
        raise SafetyBlock("feature_index_group_set_mismatch")
    if (index.get("manifest_fingerprint") != manifest_fingerprint(rows) or
            index.get("config_fingerprint") != _execution_fingerprint(cfg) or
            index.get("code_fingerprint") != _code_fingerprint() or
            index.get("identity_contract_version") != MANIFEST_IDENTITY_VERSION):
        raise SafetyBlock("feature_index_fingerprint_mismatch")
    for sid in expected_sessions:
        meta_path = features_root / sid / "meta.json"
        if not meta_path.is_file():
            raise SafetyBlock(f"feature_session_meta_missing:{sid}")
        meta = load_json(meta_path)
        if meta.get("session_id") != sid:
            raise SafetyBlock(f"feature_session_identity_mismatch:{sid}")
        if meta.get("feature_version") != FEATURES_VERSION:
            raise SafetyBlock(f"feature_version_mismatch:{sid}")
        if (meta.get("manifest_fingerprint") != manifest_fingerprint(rows) or
                meta.get("config_fingerprint") != _execution_fingerprint(cfg) or
                meta.get("code_fingerprint") != _code_fingerprint() or
                meta.get("identity_contract_version") != MANIFEST_IDENTITY_VERSION or
                index.get("session_meta_sha256", {}).get(sid) != sha256_file(meta_path)):
            raise SafetyBlock(f"feature_metadata_fingerprint_mismatch:{sid}")
        status = meta.get("candidate_status", {})
        if not status and cfg.get("profile") == "main_pending":
            raise SafetyBlock(f"candidate_status_missing:{sid}")
        for name, item in status.items():
            artifact = features_root / sid / f"{name}.npz"
            if item.get("status") == "ok" and (not artifact.is_file() or
                    meta.get("artifacts_sha256", {}).get(artifact.name) != sha256_file(artifact)):
                raise SafetyBlock(f"feature_candidate_artifact_missing_or_corrupt:{sid}:{name}")
            if item.get("status") == "failed" and artifact.exists():
                raise SafetyBlock(f"failed_candidate_has_artifact:{sid}:{name}")
            if item.get("status") == "failed" and item.get("failure_scope") not in {"candidate_specific", "unclassified"}:
                raise SafetyBlock(f"failed_candidate_scope_missing:{sid}:{name}")
            if item.get("status") not in {"ok", "failed"}:
                raise SafetyBlock(f"feature_candidate_status_invalid:{sid}:{name}")
        for name, digest in meta.get("artifacts_sha256", {}).items():
            p = features_root / sid / name
            if not p.is_file() or sha256_file(p) != digest:
                raise SafetyBlock(f"feature_artifact_integrity_failed:{sid}:{name}")
        expected = ({f"{name}.npz" for name, item in status.items() if item.get("status") == "ok"}
                    if status else {candidate_name(c) + ".npz" for c in candidates(cfg)}) | {"shared.npz"}
        if set(meta.get("artifacts_sha256", {})) != expected:
            raise SafetyBlock(f"feature_artifact_set_mismatch:{sid}")
        if status and set(status) != {candidate_name(c) for c in candidates(cfg)}:
            raise SafetyBlock(f"feature_candidate_set_mismatch:{sid}")
        if set(meta.get("source_sha256", {})) != {"depth_frames.npy", "K.npy", "labels_gt.npy", "meta.json"}:
            raise SafetyBlock(f"feature_source_hash_set_mismatch:{sid}")


def _verify_attached_source_inputs(rows: list[dict], data_root: Path, features_root: Path) -> dict:
    active = [row for row in rows if row.get("role", "").lower() != "excluded"]
    required = ("depth_frames.npy", "K.npy", "labels_gt.npy", "meta.json")
    paths = {row["session_id"]: safe_session_path(data_root, row["path_rel"]) for row in active}
    complete = {sid: all((folder / name).is_file() for name in required) for sid, folder in paths.items()}
    any_file = any(any((folder / name).exists() for name in required) for folder in paths.values())
    if not any(complete.values()):
        if any_file:
            raise SafetyBlock("attached_source_inputs_partial_but_no_complete_session")
        return {"status": "not_attached_cache_only", "source_hashes_rechecked": False}
    if not all(complete.values()):
        raise SafetyBlock("attached_source_inputs_incomplete:" + ",".join(s for s, ok in complete.items() if not ok))
    preflight = preflight_inputs(rows, data_root)
    if not preflight["ok"]:
        raise SafetyBlock("attached_source_preflight_failed:" + ";".join(preflight["missing_or_invalid"][:30]))
    mismatches = []
    for sid, folder in paths.items():
        metadata = load_json(features_root / sid / "meta.json")
        current = {name: sha256_file(folder / name) for name in required}
        if metadata.get("source_sha256") != current:
            mismatches.append(sid)
    if mismatches:
        raise SafetyBlock("attached_source_hash_mismatch:" + ",".join(sorted(mismatches)))
    return {"status": "attached_and_hashes_match", "source_hashes_rechecked": True}


def _import_source_folds(source: Path | None, run_dir: Path, cfg: dict, rows: list[dict], groups: dict,
                         requested: list[str] | None = None) -> list[str]:
    if source is None:
        return []
    _validate_source(source, cfg, rows)
    imported = []
    gids = requested if requested is not None else sorted(groups)
    for gid in gids:
        src_record = source / "folds" / gid / "result.json"
        if not src_record.is_file():
            continue
        record = load_json(src_record)
        if record.get("predictions_file") != "predictions.npz":
            raise SafetyBlock(f"checkpoint_source_fold_invalid_prediction_path:{gid}")
        src_pred = src_record.parent / record["predictions_file"]
        if (record.get("state") != "done" or not src_pred.is_file() or
                sha256_file(src_pred) != record.get("predictions_sha256") or
                record.get("identity_contract_version") != MANIFEST_IDENTITY_VERSION or
                record.get("active_group_ids") != sorted(groups) or
                record.get("split_unit") != ("session_proxy" if cfg["profile"] == "pilot_diagnostic_session" else "physical_hole") or
                record.get("group_id") != gid or
                sorted(record.get("outer_train_groups", [])) != sorted(g for g in groups if g != gid) or
                record.get("manifest_fingerprint") != manifest_fingerprint(rows) or
                record.get("config_fingerprint") != _execution_fingerprint(cfg)):
            raise SafetyBlock(f"checkpoint_source_fold_invalid:{gid}")
        dst_dir = run_dir / "folds" / gid
        dst_record = dst_dir / "result.json"
        if dst_record.exists():
            _verify_fold(run_dir, gid)
            continue
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst_pred = dst_dir / src_pred.name
        shutil.copyfile(src_pred, dst_pred)
        if sha256_file(dst_pred) != record["predictions_sha256"]:
            raise SafetyBlock(f"checkpoint_copy_integrity_failed:{gid}")
        atomic_write_json(dst_record, record)
        imported.append(gid)
    return imported


def _prepare_feature_cache(cfg: dict, rows: list[dict], groups: dict, root: Path, run_dir: Path,
                           manifest_hash: str) -> dict:
    data_root = _resolve(root, cfg["paths"]["data_root"])
    features_root = run_dir / "features"
    sessions = _feature_scope_rows(rows, cfg)
    groups = _feature_scope_groups(rows, cfg)
    complete, failed = [], []
    for row in sessions:
        sid_dir = features_root / row["session_id"]
        meta_path = sid_dir / "meta.json"
        if meta_path.is_file():
            meta = load_json(meta_path)
            expected_sources = {n: sha256_file(_resolve(data_root, row["path_rel"]) / n)
                                for n in ("depth_frames.npy", "K.npy", "labels_gt.npy", "meta.json")}
            if (meta.get("manifest_fingerprint") == manifest_hash and
                    meta.get("config_fingerprint") == _execution_fingerprint(cfg) and
                    meta.get("code_fingerprint") == _code_fingerprint() and
                    meta.get("identity_contract_version") == MANIFEST_IDENTITY_VERSION and
                    meta.get("source_sha256") == expected_sources and
                    all((sid_dir / f"{candidate_name(c)}.npz").is_file() for c in candidates(cfg)) and
                    (sid_dir / "shared.npz").is_file()):
                complete.append(row["session_id"])
                continue
            raise SafetyBlock(f"feature_cache_incompatible_refusing_overwrite:{row['session_id']}")
        if sid_dir.exists() and any(sid_dir.iterdir()):
            raise SafetyBlock(f"partial_feature_cache_requires_manual_review:{row['session_id']}")
        try:
            prepare_session_features(row, data_root=data_root, session_out=sid_dir, cfg=cfg,
                                     manifest_hash=manifest_hash, config_hash=_execution_fingerprint(cfg),
                                     code_hash=_code_fingerprint())
            complete.append(row["session_id"])
        except Exception as exc:
            failed.append({"session_id": row["session_id"], "error": f"{type(exc).__name__}:{exc}"})
            atomic_write_json(run_dir / "feature_failures.json", {"completed": complete, "failed": failed})
            raise
    session_meta_hashes = {sid: sha256_file(features_root / sid / "meta.json") for sid in complete
                           if (features_root / sid / "meta.json").is_file()}
    index = {"state": "complete" if not failed and len(complete) == len(sessions) else "partial",
             "sessions": complete, "failed": failed, "groups": groups, "manifest_fingerprint": manifest_hash,
             "identity_contract_version": MANIFEST_IDENTITY_VERSION,
             "config_fingerprint": _execution_fingerprint(cfg), "code_fingerprint": _code_fingerprint(),
             "candidate_names": [candidate_name(c) for c in candidates(cfg)],
             "session_meta_sha256": session_meta_hashes}
    atomic_write_json(run_dir / "feature_manifest.json", index)
    if index["state"] == "complete":
        _verify_feature_tree(features_root, cfg, rows, index)
    return index


def cmd_execute(config_path: str, *, mode: str, execute: bool = False, confirm_training: str | None = None,
                group_id: str | None = None, all_remaining: bool = False,
                repo_root: str | None = None, manifest_override: str | None = None) -> dict:
    cfg, cp, root = _load(config_path, repo_root)
    if cfg.get("profile") == "e2_pretest":
        raise SafetyBlock("e2_pretest_profile_is_preflight_only")
    # Authorization is checked before manifest, data paths, hashes, or array headers are touched.
    assert_execution_authorized(cfg, mode=mode, execute=execute, confirm_training=confirm_training,
                                allow_modes={"prepare-features", "one-fold", "resume", "aggregate", "main-experiment"})
    if mode == "main-experiment" and cfg.get("profile") != "main_pending":
        raise SafetyBlock("main_experiment_requires_main_pending_profile")
    if mode == "main-experiment" and not (cfg["evaluation"].get("selection_rule_approved") and
                                            cfg["evaluation"].get("candidate_tiebreak_approved")):
        raise SafetyBlock("main_selection_rule_or_tiebreak_not_approved")
    if cfg.get("profile") == "main_pending" and mode not in {"prepare-features", "main-experiment"}:
        raise SafetyBlock("main_profile_requires_main_experiment_mode")
    if mode == "one-fold" and (not group_id or all_remaining):
        raise SafetyBlock("one-fold_requires_exactly_one_explicit_group_id")
    if mode == "resume" and bool(group_id) == bool(all_remaining):
        raise SafetyBlock("resume_requires_either_one_group_id_or_all_remaining")
    if mode != "resume" and all_remaining:
        raise SafetyBlock("all_remaining_only_valid_for_resume")
    if mode in {"one-fold", "resume"} and not (cfg["evaluation"].get("selection_rule_approved") and cfg["evaluation"].get("candidate_tiebreak_approved")):
        raise SafetyBlock("18_candidate_aggregation_and_tiebreak_not_approved")
    if mode == "prepare-features" and not isinstance(cfg.get("features", {}).get("pilot_vdepth"), dict):
        raise SafetyBlock("pilot_vdepth_parameters_missing_before_output_creation")
    ce = validate_config(cfg)
    if ce:
        raise SafetyBlock("config_invalid:" + ",".join(ce))
    manifest_path, rows, me = _manifest(cfg, root, manifest_override)
    if me:
        raise SafetyBlock("manifest_invalid:" + ",".join(me))
    if cfg["profile"] == "main_pending":
        main_errors = check_main_activation(rows)
        if main_errors:
            raise SafetyBlock("main_pending_locked:" + ",".join(main_errors))
    groups = active_groups(rows, cfg["profile"])
    if len(groups) < 3:
        raise SafetyBlock("nested_validation_requires_at_least_three_groups")
    if group_id is not None and group_id not in groups:
        raise SafetyBlock(f"unknown_group_id:{group_id}")
    data_root = _resolve(root, cfg["paths"]["data_root"])
    if mode == "prepare-features":
        preflight = preflight_inputs(_rows_for_preflight(rows, cfg["profile"]), data_root)
        if not preflight["ok"]:
            raise SafetyBlock("input_preflight_failed:" + ";".join(preflight["missing_or_invalid"][:30]))
    run_dir = _run_dir(cfg, root)
    feature_root = None
    source_verification = None
    if mode in {"one-fold", "resume"}:
        feature_root = _available_features_root(run_dir, cfg, root, rows)
        source_verification = _verify_attached_source_inputs(rows, data_root, feature_root)
    meta = _validate_run_identity(run_dir, cfg, rows)
    manifest_hash = manifest_fingerprint(rows)
    permit = _issue_permit(mode, cfg["profile"], cfg["run_id"])
    if mode == "main-experiment":
        dev_preflight = preflight_inputs(_rows_for_preflight(rows, "main_pending"), data_root)
        if not dev_preflight["ok"]:
            raise SafetyBlock("main_development_preflight_failed:" + ";".join(dev_preflight["missing_or_invalid"][:30]))
        feature_root = _available_features_root(run_dir, cfg, root, rows)

        def cached_scene(row, candidate):
            sid = row["session_id"]
            meta = load_json(feature_root / sid / "meta.json")
            status = meta.get("candidate_status", {}).get(candidate_name(candidate), {})
            if status.get("status") == "failed" and status.get("failure_scope") == "candidate_specific":
                raise CandidateSpecificFailure(f"{sid}:{candidate_name(candidate)}:{status.get('reason')}")
            if status.get("status") != "ok":
                raise SafetyBlock(f"main_candidate_status_unresolved:{sid}:{candidate_name(candidate)}")
            return load_group_data(feature_root, [sid], candidate)

        test_root = run_dir / "final_test_features"
        test_open_recorded = False
        def final_test_scene(row, candidate):
            nonlocal test_open_recorded
            if not test_open_recorded:
                run_meta_path = run_dir / "run_meta.json"
                run_meta = load_json(run_meta_path)
                run_meta["final_test_opened"] = True
                atomic_write_json(run_meta_path, run_meta)
                test_open_recorded = True
            sid_dir = test_root / row["session_id"]
            if not (sid_dir / "meta.json").is_file():
                if sid_dir.exists() and any(sid_dir.iterdir()):
                    raise SafetyBlock(f"partial_final_test_feature_cache:{row['session_id']}")
                prepare_session_features(row, data_root=data_root, session_out=sid_dir, cfg=cfg,
                                         manifest_hash=manifest_hash,
                                         config_hash=_execution_fingerprint(cfg), code_hash=_code_fingerprint())
            meta = load_json(sid_dir / "meta.json")
            status = meta.get("candidate_status", {}).get(candidate_name(candidate), {})
            if status.get("status") != "ok":
                raise SafetyBlock(f"final_test_candidate_unavailable:{row['session_id']}:{status.get('reason')}")
            return load_group_data(test_root, [row["session_id"]], candidate)

        run_meta_path = run_dir / "run_meta.json"
        run_meta = load_json(run_meta_path)
        run_meta.update({"state": "main_running", "training_executed": True,
                         "inference_executed": False, "final_test_opened": False})
        atomic_write_json(run_meta_path, run_meta)
        result = run_main_five_fold_experiment(rows=rows, config=cfg, feature_loader=cached_scene,
                                               test_feature_loader=final_test_scene,
                                               output_dir=run_dir / "main_experiment",
                                               deps=production_dependencies(profile="main_pending"),
                                               permit=permit)
        run_meta_path = run_dir / "run_meta.json"
        run_meta = load_json(run_meta_path)
        run_meta.update({"state": "main_complete" if not result["test_failures"] else "main_test_incomplete",
                         "training_executed": True, "inference_executed": True,
                         "main_results": "main_experiment/main_results.json",
                         "test_failure_count": len(result["test_failures"])})
        atomic_write_json(run_meta_path, run_meta)
        return {"ok": True, "mode": mode, "run_dir": str(run_dir),
                "result_path": str(run_dir / "main_experiment" / "main_results.json"),
                "model_bundle": str(run_dir / "main_experiment" / "model_bundle.json"),
                "development_records": result["development_rows"], "test_records": result["test_rows"]}
    if mode == "prepare-features":
        result = _prepare_feature_cache(cfg, rows, groups, root, run_dir, manifest_hash)
        return {"ok": result["state"] == "complete", "mode": mode, "run_dir": str(run_dir),
                "feature_state": result["state"], "sessions": len(result["sessions"]), "groups": len(groups)}
    if mode in {"one-fold", "resume"}:
        source = _checkpoint_source(cfg, root)
        _import_source_folds(source, run_dir, cfg, rows, groups,
                             requested=([group_id] if mode == "one-fold" and group_id else None))
        done = {}
        for gid in groups:
            rec = _verify_fold(run_dir, gid)
            if rec is not None:
                _verify_fold_identity(rec, cfg, rows, gid, groups)
                done[gid] = rec
        targets = [group_id] if mode == "one-fold" else ([group_id] if group_id else [g for g in sorted(groups) if g not in done])
        if mode == "one-fold" and group_id in done:
                return {"ok": True, "mode": mode, "group_id": group_id, "status": "already_complete_verified",
                        "completed": sorted(done), "remaining": sorted(set(groups) - set(done)),
                        "source_data_verification": source_verification}
        if mode == "resume" and group_id and group_id in done:
            raise SafetyBlock(f"resume_group_already_complete:{group_id}")
        if mode == "resume" and all_remaining and not targets:
            return {"ok": True, "mode": mode, "completed": [], "remaining": []}
        cands = candidates(cfg)
        deps = production_dependencies(profile=cfg["profile"])
        outputs = []
        for gid in targets:
            fold_dir = run_dir / "folds" / gid
            if fold_dir.exists() and (fold_dir / "result.json").exists():
                raise SafetyBlock(f"fold_output_exists_but_not_valid:{gid}")
            fold_dir.mkdir(parents=True, exist_ok=True)
            fold_config = {"candidate_list": cands, "baseline_thresholds": cfg["thresholds"]["baseline_t_hole_mm"],
                           "max_points": cfg["sampling"]["max_points_per_hole"], "seed": cfg["seed"],
                           "group_unit": "session_proxy" if cfg["profile"] == "pilot_diagnostic_session" else "physical_hole"}
            def group_data(g, c):
                return production_group_data(feature_root, groups, g, c)
            result = run_outer_fold_controller(groups=groups, test_group=gid, config=fold_config,
                                               group_data=group_data, output_dir=fold_dir,
                                               deps=deps, permit=permit, selection_approved=True)
            data_provenance = {}
            for sid in sorted({sid for session_list in groups.values() for sid in session_list}):
                feature_meta_path = feature_root / sid / "meta.json"
                feature_meta = load_json(feature_meta_path)
                data_provenance[sid] = {
                    "feature_meta_sha256": sha256_file(feature_meta_path),
                    "source_sha256": feature_meta.get("source_sha256", {}),
                    "artifacts_sha256": feature_meta.get("artifacts_sha256", {}),
                }
            pred_path = fold_dir / "predictions.npz"
            result.update({"profile": cfg["profile"], "run_id": cfg["run_id"],
                           "config_fingerprint": _execution_fingerprint(cfg),
                           "code_fingerprint": _code_fingerprint(),
                           "manifest_fingerprint": manifest_hash,
                           "predictions_sha256": sha256_file(pred_path),
                           "features_version": FEATURES_VERSION,
                           "seed": int(cfg["seed"]),
                           "sampling_algorithm": cfg["sampling"]["algorithm"],
                           "sampling_max_points": int(cfg["sampling"]["max_points_per_hole"]),
                           "split_unit": fold_config["group_unit"],
                           "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                           "active_group_ids": sorted(groups),
                           "source_data_verification": source_verification,
                           "data_provenance": data_provenance})
            atomic_write_json(fold_dir / "result.json", result)
            outputs.append(gid)
        completed = []
        for gid in sorted(groups):
            record = _verify_fold(run_dir, gid)
            if record is not None:
                _verify_fold_identity(record, cfg, rows, gid, groups)
                completed.append(gid)
        return {"ok": True, "mode": mode, "processed_now": outputs, "completed": completed,
                "remaining": sorted(set(groups) - set(completed)), "run_dir": str(run_dir),
                "source_data_verification": source_verification}
    if mode == "aggregate":
        _import_source_folds(_checkpoint_source(cfg, root), run_dir, cfg, rows, groups)
        records = {}
        for gid in sorted(groups):
            record = _verify_fold(run_dir, gid)
            if record is None:
                raise SafetyBlock(f"aggregate_blocked_incomplete_outer_folds:{gid}")
            _verify_fold_identity(record, cfg, rows, gid, groups)
            if (record.get("manifest_fingerprint") != manifest_hash or
                    record.get("config_fingerprint") != _execution_fingerprint(cfg) or
                    record.get("code_fingerprint") != _code_fingerprint()):
                raise SafetyBlock(f"aggregate_checkpoint_incompatible:{gid}")
            records[gid] = record
        result = aggregate_records(records, sorted(groups))
        result.update({"profile": cfg["profile"], "run_id": cfg["run_id"],
                       "manifest_fingerprint": manifest_hash, "config_fingerprint": _execution_fingerprint(cfg)})
        out = run_dir / "aggregate_summary.json"
        if out.exists():
            old = load_json(out)
            if old != result:
                raise SafetyBlock("aggregate_output_exists_and_differs_refusing_overwrite")
        else:
            atomic_write_json(out, result)
        return {"ok": True, "mode": mode, "result_path": str(out), "group_count": len(groups)}
    raise SafetyBlock(f"unsupported_mode:{mode}")
