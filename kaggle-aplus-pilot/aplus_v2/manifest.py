from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

REQUIRED_MANIFEST_COLS = [
    "session_id", "physical_hole_id", "identity_verified", "role", "primary_session",
    "unit", "path_rel", "frames_actual", "depth_unit", "label_version", "calibration_source", "status",
]
MAIN_MANIFEST_COLS = ["scene_id", "road_id", "scene_type", "surface_category", "hole_id",
                      "negative_confirmed", "annotation_flag", "review_status", "split", "fold"]
BOOL_TRUE = {"true", "1", "yes", "y"}
BOOL_FALSE = {"false", "0", "no", "n"}
ALLOWED_ROLES = {"pilot", "main", "excluded", "pretest", "dev"}
MANIFEST_IDENTITY_VERSION = "logical-manifest-v2-path-independent"

# From A3 run_config + audit.csv (metadata only; no data loaded)
A3_FRAME_COUNTS = {
    "L01": 30, "L02": 30, "L03": 27, "L04": 27, "L06": 27, "L08": 27,
    "L09": 27, "L10": 27, "L12": 27, "L13": 27, "L14": 27,
}


def _is_true(v: str) -> bool:
    return str(v or "").strip().lower() in BOOL_TRUE


def _is_bool(v: str) -> bool:
    return str(v or "").strip().lower() in (BOOL_TRUE | BOOL_FALSE)


def read_manifest(path: str | Path) -> list[dict]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def validate_manifest(rows: list[dict], profile: str) -> list[str]:
    errors = []
    if not rows:
        return ["manifest:empty"]
    cols = list(rows[0].keys())
    for c in REQUIRED_MANIFEST_COLS:
        if c not in cols:
            errors.append(f"manifest:missing_column:{c}")
    if profile == "main_pending":
        for c in MAIN_MANIFEST_COLS:
            if c not in cols:
                errors.append(f"manifest:missing_column:{c}")
    seen = set()
    seen_scene = set()
    seen_hole = set()
    seen_main_physical = set()
    by_phys: dict[str, list[dict]] = {}
    for i, r in enumerate(rows, start=2):
        sid = (r.get("session_id") or "").strip()
        if not sid:
            errors.append(f"manifest:row{i}:missing_session_id")
        if sid in seen:
            errors.append(f"manifest:row{i}:duplicate_session_id:{sid}")
        seen.add(sid)
        ph = (r.get("physical_hole_id") or "").strip()
        scene_kind = (r.get("scene_type") or "").strip().lower()
        if not ph and not (profile == "main_pending" and scene_kind == "negative") and not (
                profile == "e2_pretest" and (r.get("role") or "").strip().lower() == "pretest"):
            errors.append(f"manifest:row{i}:missing_physical_hole_id")
        iv = (r.get("identity_verified") or "").strip().lower()
        if not _is_bool(iv):
            errors.append(f"manifest:row{i}:invalid_identity_verified")
        role = (r.get("role") or "").strip().lower()
        if role not in ALLOWED_ROLES:
            errors.append(f"manifest:row{i}:invalid_role:{role}")
        if str(r.get("depth_unit", "")).strip() not in {"mm", "m"}:
            errors.append(f"manifest:row{i}:invalid_depth_unit:{sid}")
        frames = (r.get("frames_actual") or "").strip()
        if frames:
            try:
                n = int(frames)
                if n <= 0:
                    errors.append(f"manifest:row{i}:invalid_frames_actual")
            except ValueError:
                errors.append(f"manifest:row{i}:invalid_frames_actual")
        # cross-check known A3 frame counts (metadata guard)
        if sid in A3_FRAME_COUNTS and frames:
            try:
                if int(frames) != A3_FRAME_COUNTS[sid]:
                    errors.append(f"manifest:row{i}:frames_mismatch_a3_audit:{sid}:{frames}!={A3_FRAME_COUNTS[sid]}")
            except ValueError:
                errors.append(f"manifest:row{i}:invalid_frames_actual:{sid}")
        if ph:
            by_phys.setdefault(ph, []).append(r)
        if profile == "main_pending" and role != "excluded":
            scene = (r.get("scene_id") or "").strip()
            road = (r.get("road_id") or "").strip()
            scene_type = (r.get("scene_type") or "").strip().lower()
            split = (r.get("split") or "").strip().lower()
            if not scene or scene in seen_scene:
                errors.append(f"manifest:row{i}:duplicate_or_missing_scene_id:{sid}")
            seen_scene.add(scene)
            if not road:
                errors.append(f"manifest:row{i}:missing_road_id:{sid}")
            if scene_type not in {"positive", "negative"}:
                errors.append(f"manifest:row{i}:invalid_scene_type:{sid}")
            if split and split not in {"development", "test"}:
                errors.append(f"manifest:row{i}:invalid_split:{sid}")
            if split == "test" and (r.get("fold") or "").strip():
                errors.append(f"manifest:row{i}:test_fold_must_be_empty:{sid}")
            if scene_type == "negative":
                if (r.get("negative_confirmed") or "").strip() != "1":
                    errors.append(f"manifest:row{i}:negative_not_confirmed:{sid}")
                if (r.get("surface_category") or "").strip() not in {"intact", "rough", "flat_patch", "thin_crack"}:
                    errors.append(f"manifest:row{i}:negative_category_invalid:{sid}")
                if (r.get("hole_id") or "").strip():
                    errors.append(f"manifest:row{i}:negative_hole_id_must_be_empty:{sid}")
            elif scene_type == "positive":
                hole = (r.get("hole_id") or "").strip()
                if not hole:
                    errors.append(f"manifest:row{i}:positive_hole_id_missing:{sid}")
                elif hole in seen_hole:
                    errors.append(f"manifest:row{i}:duplicate_hole_id:{hole}")
                seen_hole.add(hole)
            if (r.get("primary_session") or "").strip().lower() not in BOOL_TRUE:
                errors.append(f"manifest:row{i}:main_session_not_primary:{sid}")
            if (r.get("annotation_flag") or "").strip() not in {"0", "1"}:
                errors.append(f"manifest:row{i}:annotation_flag_invalid:{sid}")
            if (r.get("review_status") or "").strip().lower() != "frozen":
                errors.append(f"manifest:row{i}:labels_not_frozen:{sid}")
            if scene_type == "positive" and iv not in BOOL_TRUE:
                errors.append(f"manifest:row{i}:main_requires_identity_verified:{sid}")
            if role == "main" and scene_type == "positive" and ph:
                if ph in seen_main_physical:
                    errors.append(f"manifest:row{i}:duplicate_main_physical_hole_id:{ph}")
                seen_main_physical.add(ph)
            if role not in {"main", "excluded"}:
                errors.append(f"manifest:row{i}:main_role_invalid:{sid}:{role}")
            if role == "main" and scene_type == "positive" and (ph.startswith("UNKNOWN_") or not ph):
                errors.append(f"manifest:row{i}:main_unknown_physical_hole_id:{sid}")
        if profile == "e2_pretest" and role not in {"pretest", "excluded"}:
            errors.append(f"manifest:row{i}:e2_role_invalid:{role}")
        if profile == "pilot_existing":
            if role not in {"pilot", "excluded"}:
                errors.append(f"manifest:row{i}:pilot_existing_role_invalid:{role}")
            if role == "pilot" and (iv not in BOOL_TRUE or ph.startswith("UNKNOWN_")):
                errors.append(f"manifest:row{i}:physical_identity_unverified:{sid}")
        if profile == "pilot_diagnostic_session" and role not in {"pilot", "excluded"}:
            errors.append(f"manifest:row{i}:pilot_diagnostic_role_invalid:{role}")
        if profile == "main_pending" and role not in {"main", "excluded"}:
            errors.append(f"manifest:row{i}:main_role_invalid:{role}")
    # known physical hole must not be split across conflicting rows except explicit repeats
    for ph, items in by_phys.items():
        if ph.startswith("UNKNOWN_"):
            continue
        roles = {str(x.get("role","")).strip().lower() for x in items}
        if roles - {"main", "excluded"} and "main" in roles:
            errors.append(f"manifest:physical_hole_role_conflict:{ph}")
    return errors


def manifest_groups(rows: list[dict], *, verified_only: bool, mode: str = "physical_hole") -> dict[str, list[str]]:
    """Unknown proxy IDs stay session groups; repeated explicit physical IDs remain together."""
    groups: dict[str, list[str]] = {}
    for r in rows:
        role = (r.get("role") or "").strip().lower()
        if role == "excluded":
            continue
        sid = (r.get("session_id") or "").strip()
        ph = (r.get("physical_hole_id") or "").strip()
        iv = _is_true(r.get("identity_verified"))
        if mode == "session_proxy":
            key = ph if ph and not ph.startswith("UNKNOWN_") else sid
        else:
            if verified_only and not iv:
                continue
            if not ph or ph.startswith("UNKNOWN_"):
                # unknown cannot be merged as same physical hole
                if verified_only:
                    continue
                key = f"UNVERIFIED::{sid}"
            else:
                key = ph
        groups.setdefault(key, []).append(sid)
    # stable order
    return {k: sorted(v) for k, v in sorted(groups.items())}


def active_groups(rows: list[dict], profile: str) -> dict[str, list[str]]:
    if profile == "e2_pretest":
        return {f"E2::{r['session_id']}": [r["session_id"]] for r in sorted(rows, key=lambda x: x["session_id"])
                if (r.get("role") or "").strip().lower() == "pretest"}
    if profile == "pilot_diagnostic_session":
        return manifest_groups(rows, verified_only=False, mode="session_proxy")
    if profile in {"pilot_existing", "main_pending"}:
        return manifest_groups(rows, verified_only=True, mode="physical_hole")
    raise ValueError(f"unknown profile: {profile}")


def check_main_activation(rows: list[dict]) -> list[str]:
    if any(str(r.get("scene_id", "")).strip() for r in rows):
        errors = []
        status = main_allocation_status(rows)
        if not status["quota_ok"]:
            errors.append("main_blocked:split_or_42_28_18_12_quota_pending")
        if not status["road_separation_ok"]:
            errors.append("main_blocked:road_leakage_across_splits")
        for row in rows:
            if row.get("role") == "main" and row.get("scene_type") == "positive":
                if not _is_true(row.get("identity_verified")):
                    errors.append(f"main_blocked:identity_not_verified:{row.get('session_id')}")
        return errors
    errors = []
    main_rows = []
    for r in rows:
        sid = r.get("session_id", "")
        ph = (r.get("physical_hole_id") or "").strip()
        iv = _is_true(r.get("identity_verified"))
        role = (r.get("role") or "").strip().lower()
        if role == "excluded":
            continue
        main_rows.append(r)
        if not iv:
            errors.append(f"main_blocked:identity_not_verified:{sid}")
        if role in {"pilot", "pretest", "dev"}:
            errors.append(f"main_blocked:pilot_or_pretest_in_main:{sid}")
        if ph.startswith("UNKNOWN_") or not ph:
            errors.append(f"main_blocked:unknown_physical_hole_id:{sid}")
    # unique physical holes count
    phys = { (r.get("physical_hole_id") or "").strip() for r in main_rows }
    phys.discard("")
    if len(phys) < 20:
        errors.append(f"main_blocked:below_operational_minimum_20:{len(phys)}")
    for ph in phys:
        items = [r for r in main_rows if (r.get("physical_hole_id") or "").strip() == ph]
        if len(items) != 1 or (items[0].get("primary_session") or "").lower() != "true":
            errors.append(f"main_blocked:requires_one_primary_session_per_hole:{ph}")
    return errors


def normalized_manifest_identity(rows: list[dict]) -> list[dict]:
    """Scientific manifest identity excludes runtime folder placement."""
    logical_fields = (
        "session_id", "physical_hole_id", "identity_verified", "role", "primary_session",
        "unit", "frames_actual", "depth_unit", "label_version", "calibration_source", "status",
    )
    return [{field: str(row.get(field, "")).strip() for field in logical_fields}
            for row in sorted(rows, key=lambda item: str(item.get("session_id", "")))]


def manifest_fingerprint(rows: list[dict]) -> str:
    payload = json.dumps({"version": MANIFEST_IDENTITY_VERSION,
                          "rows": normalized_manifest_identity(rows)},
                         ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def summarize_manifest(rows: list[dict]) -> dict:
    by_role = {}
    unknown = []
    unverified = []
    for r in rows:
        role = (r.get("role") or "").strip().lower()
        by_role[role] = by_role.get(role, 0) + 1
        sid = r.get("session_id")
        if str(r.get("physical_hole_id", "")).startswith("UNKNOWN_"):
            unknown.append(sid)
        if not _is_true(r.get("identity_verified")):
            unverified.append(sid)
    return {"n_rows": len(rows), "by_role": by_role, "unknown_physical_hole_ids": unknown, "unverified_identity": unverified}


def main_allocation_status(rows: list[dict]) -> dict:
    """Metadata-only quota and road-separation check; does not open session files."""
    active = [r for r in rows if (r.get("role") or "").strip().lower() == "main"]
    assigned = [r for r in active if (r.get("split") or "").strip()]
    roads: dict[str, set[str]] = {}
    for row in assigned:
        roads.setdefault(str(row.get("road_id", "")), set()).add(str(row["split"]).strip())
    split_conflicts = sorted(road for road, values in roads.items() if len(values) != 1 or "" in values)
    counts = {}
    for split in ("development", "test"):
        for kind in ("positive", "negative"):
            counts[f"{split}_{kind}"] = sum(r.get("split") == split and r.get("scene_type") == kind for r in active)
    complete = len(assigned) == len(active) and bool(active)
    target = {"development_positive": 42, "development_negative": 28,
              "test_positive": 18, "test_negative": 12}
    quota_ok = complete and counts == target
    return {"state": "ready_for_fold_planning" if quota_ok and not split_conflicts else "pending",
            "assigned_rows": len(assigned), "main_rows": len(active), "counts": counts,
            "target": target, "quota_ok": quota_ok, "road_split_conflicts": split_conflicts,
            "road_separation_ok": not split_conflicts}


def write_main_assignments(rows: list[dict], folds: list[dict], path: str | Path) -> Path:
    """Write a new reproducible assignment sidecar; never overwrites manifest or prior plan."""
    import csv
    fold_by_scene = {sid: fold["fold"] for fold in folds for sid in fold["validation_scene_ids"]}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["scene_id", "session_id", "road_id", "split", "fold"],
                                lineterminator="\n")
        writer.writeheader()
        for row in rows:
            if row.get("role") != "main":
                continue
            scene = str(row["scene_id"])
            writer.writerow({"scene_id": scene, "session_id": row["session_id"],
                             "road_id": row["road_id"], "split": row["split"],
                             "fold": fold_by_scene.get(scene, "")})
    return path
