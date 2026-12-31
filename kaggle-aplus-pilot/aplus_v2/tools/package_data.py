from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

ALLOWLIST = ("depth_frames.npy", "K.npy", "labels_gt.npy", "meta.json")
MAIN_ALLOWLIST = (*ALLOWLIST, "rgb.png")
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z")


def session_member(session_id: str, filename: str) -> str:
    if not SESSION_ID.fullmatch(session_id) or session_id in {".", ".."}:
        raise ValueError(f"invalid_session_id:{session_id!r}")
    if filename not in MAIN_ALLOWLIST:
        raise ValueError(f"file_not_allowlisted:{filename}")
    return PurePosixPath("sessions", session_id, filename).as_posix()


def build_plan(data_root: Path, manifest: Path, *, split: str | None = None) -> dict:
    root = data_root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"data_root_not_found:{root}")
    if not manifest.is_file():
        raise FileNotFoundError(f"manifest_not_found:{manifest}")
    with manifest.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("manifest_missing_header")
        fieldnames = list(reader.fieldnames)
        local_rows = list(reader)
    if "session_id" not in fieldnames or "path_rel" not in fieldnames or "role" not in fieldnames:
        raise ValueError("manifest_missing_required_columns:session_id,path_rel,role")

    entries: list[tuple[Path, str]] = []
    packaged_rows: list[dict] = []
    seen_ids: set[str] = set()
    seen_sources: set[Path] = set()
    seen_members: set[str] = set()
    excluded_ids: list[str] = []
    is_main = any((row.get("role") or "").strip().lower() == "main" for row in local_rows)
    if is_main and split not in {"development", "test"}:
        raise ValueError("main_package_requires_explicit_development_or_test_split")
    if is_main and any((row.get("role") or "").strip().lower() not in {"main", "excluded"} for row in local_rows):
        raise ValueError("main_package_cannot_mix_profiles")
    if is_main and any((row.get("role") or "").strip().lower() == "main" and
                       (row.get("split") or "").strip().lower() not in {"development", "test"}
                       for row in local_rows):
        raise ValueError("main_manifest_contains_invalid_split")
    allowlist = MAIN_ALLOWLIST if is_main else ALLOWLIST
    for row in local_rows:
        sid = (row.get("session_id") or "").strip()
        if sid in seen_ids:
            raise ValueError(f"duplicate_session_id:{sid}")
        seen_ids.add(sid)
        if (row.get("role") or "").strip().lower() == "excluded":
            excluded_ids.append(sid)
            continue
        if is_main and (row.get("split") or "").strip().lower() != split:
            continue
        rel_text = (row.get("path_rel") or "").strip().replace("\\", "/")
        rel = PurePosixPath(rel_text)
        if not rel_text or rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"unsafe_path_rel:{sid}:{rel_text}")
        source_dir = (root / Path(*rel.parts)).resolve()
        if root not in source_dir.parents:
            raise ValueError(f"session_path_escapes_data_root:{sid}:{rel_text}")
        if source_dir in seen_sources:
            raise ValueError(f"duplicate_session_path:{sid}:{rel_text}")
        seen_sources.add(source_dir)
        for filename in allowlist:
            source = source_dir / filename
            member = session_member(sid, filename)
            if member in seen_members:
                raise ValueError(f"duplicate_archive_member:{member}")
            seen_members.add(member)
            if not source.is_file():
                raise FileNotFoundError(f"missing_session_file:{sid}:{filename}")
            entries.append((source, member))
        packed = dict(row)
        packed["path_rel"] = PurePosixPath("sessions", sid).as_posix()
        packaged_rows.append(packed)
    if not packaged_rows:
        raise ValueError("manifest_contains_no_active_sessions")
    return {"entries": entries, "rows": packaged_rows, "fieldnames": fieldnames,
            "excluded_ids": excluded_ids, "root": root, "split": split if is_main else None,
            "allowlist": allowlist}


def manifest_bytes(plan: dict) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=plan["fieldnames"], extrasaction="raise", lineterminator="\n")
    writer.writeheader()
    writer.writerows(plan["rows"])
    return stream.getvalue().encode("utf-8")


def validate_archive_structure(archive_path: Path, expected_plan: dict | None = None) -> dict:
    with zipfile.ZipFile(archive_path, "r") as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        if len(names) != len(set(names)):
            raise ValueError("archive_duplicate_members")
        for name in names:
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts or "\\" in name:
                raise ValueError(f"archive_unsafe_member:{name}")
        if "manifest.csv" not in names:
            raise ValueError("archive_manifest_missing")
        text = archive.read("manifest.csv").decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
        if not rows:
            raise ValueError("archive_manifest_empty")
        expected_members = {"manifest.csv"}
        is_main = any((row.get("role") or "").strip().lower() == "main" for row in rows)
        allowlist = MAIN_ALLOWLIST if is_main else ALLOWLIST
        if is_main:
            split_values = {(row.get("split") or "").strip().lower() for row in rows}
            if len(split_values) != 1 or next(iter(split_values)) not in {"development", "test"}:
                raise ValueError("archive_main_split_mixed_or_invalid")
        seen: set[str] = set()
        for row in rows:
            sid = (row.get("session_id") or "").strip()
            if sid in seen:
                raise ValueError(f"archive_manifest_duplicate_session:{sid}")
            seen.add(sid)
            expected_rel = PurePosixPath("sessions", sid).as_posix()
            if row.get("path_rel") != expected_rel:
                raise ValueError(f"archive_manifest_path_mismatch:{sid}:{row.get('path_rel')}")
            expected_members.update(session_member(sid, filename) for filename in allowlist)
        if set(names) != expected_members:
            missing = sorted(expected_members - set(names))
            extra = sorted(set(names) - expected_members)
            raise ValueError(f"archive_member_set_mismatch:missing={missing}:extra={extra}")
        if expected_plan is not None:
            expected_rows = expected_plan["rows"]
            if rows != expected_rows:
                raise ValueError("archive_manifest_metadata_mismatch")
            source_members = {member for _, member in expected_plan["entries"]}
            if source_members != expected_members - {"manifest.csv"}:
                raise ValueError("archive_plan_member_mismatch")
        return {"session_count": len(rows), "session_file_count": len(expected_members) - 1,
                "member_count": len(names), "session_ids": [r["session_id"] for r in rows]}


def write_archive(plan: dict, output: Path) -> dict:
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"refusing_to_overwrite:{output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
            for source, member in plan["entries"]:
                archive.write(source, member)
            archive.writestr("manifest.csv", manifest_bytes(plan))
        return validate_archive_structure(output, plan)
    except Exception:
        if output.exists():
            output.unlink()
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Preview or create a minimal allowlisted data archive")
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--split", choices=("development", "test"), default=None,
                        help="required for main manifests; package only the selected split")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--create-archive", action="store_true", help="explicitly create a data ZIP; preview is the default")
    args = parser.parse_args(argv)
    try:
        plan = build_plan(args.data_root, args.manifest, split=args.split)
        rows = plan["rows"]
        manifest_size = len(manifest_bytes(plan))
        file_rows = [(source, member, source.stat().st_size) for source, member in plan["entries"]]
        print(f"sessions={len(rows)} excluded_rows_omitted={len(plan['excluded_ids'])}")
        for _, member, size in file_rows:
            print(f"{size}\t{member}")
        print(f"{manifest_size}\tmanifest.csv")
        print(f"total_files={len(file_rows) + 1} bytes_uncompressed={sum(x[2] for x in file_rows) + manifest_size}")
        if args.create_archive:
            if args.output is None:
                raise ValueError("--output_required_with_create_archive")
            result = write_archive(plan, args.output)
            print(f"archive_verified={result}")
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"package_data_error={type(exc).__name__}:{exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
