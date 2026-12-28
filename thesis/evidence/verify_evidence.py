"""Read-only integrity checks for registered thesis evidence packages."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "thesis" / "evidence" / "manifest.json"
SHA256 = re.compile(r"^[0-9a-f]{64}$")
ERRORS: list[str] = []


def fail(message: str) -> None:
    ERRORS.append(message)


def confined_file(relative: str, label: str) -> Path | None:
    path = (ROOT / relative).resolve()
    try:
        path.relative_to(ROOT.resolve())
    except ValueError:
        fail(f"path keluar dari repository ({label}): {relative}")
        return None
    if not path.is_file():
        fail(f"berkas tidak ditemukan ({label}): {relative}")
        return None
    return path


def main() -> int:
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: manifest tidak dapat dibaca: {exc}")
        return 1
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("packages"), list):
        fail("schema_version harus 1 dan packages harus berupa daftar")
    packages = manifest.get("packages", [])
    if not packages and manifest.get("status") == "PENDING_FINAL_DATA":
        print("PENDING: belum ada paket bukti final yang didaftarkan")
        return 2
    if manifest.get("status") != "VERIFIED":
        fail("manifest berisi paket tetapi status tingkat atas bukan VERIFIED")

    ids: set[str] = set()
    for package in packages:
        if not isinstance(package, dict):
            fail("setiap package harus berupa objek")
            continue
        package_id = package.get("id")
        if not isinstance(package_id, str) or not package_id.strip() or package_id in ids:
            fail(f"id paket kosong atau duplikat: {package_id!r}")
        ids.add(package_id)
        for key in ("run_date", "experiment", "unit", "baseline", "commit", "seed", "command"):
            if key not in package or package[key] in (None, ""):
                fail(f"{package_id}: metadata wajib kosong: {key}")
        if package.get("status") != "VERIFIED":
            fail(f"{package_id}: status paket harus VERIFIED")
        if not isinstance(package.get("sample_count"), int) or package["sample_count"] < 1:
            fail(f"{package_id}: sample_count harus bilangan bulat positif")
        commit = package.get("commit", "")
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
            fail(f"{package_id}: commit harus hash Git 7–40 karakter")
        config = package.get("config")
        if not isinstance(config, dict) or not config:
            fail(f"{package_id}: config harus berisi konfigurasi aktual")
        files = package.get("files")
        if not isinstance(files, list) or not files:
            fail(f"{package_id}: files harus berisi path dan SHA-256")
            continue
        seen: set[str] = set()
        has_report = False
        has_result = False
        for item in files:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                fail(f"{package_id}: entri files tidak valid")
                continue
            relative = item["path"]
            if relative in seen:
                fail(f"{package_id}: path duplikat: {relative}")
            seen.add(relative)
            expected = item.get("sha256", "")
            if not isinstance(expected, str) or not SHA256.fullmatch(expected):
                fail(f"{package_id}: SHA-256 tidak valid: {relative}")
                continue
            path = confined_file(relative, package_id)
            if path and hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                fail(f"{package_id}: hash tidak cocok: {relative}")
            if relative.casefold().endswith((".md", ".pdf")) and "report" in Path(relative).name.casefold():
                has_report = True
            elif path and path.suffix.casefold() in {".csv", ".json", ".txt", ".png", ".pdf", ".parquet"}:
                has_result = True
        if not has_report:
            fail(f"{package_id}: paket wajib menyertakan berkas report")
        if not has_result:
            fail(f"{package_id}: paket wajib menyertakan setidaknya satu artefak hasil")

    for error in ERRORS:
        print("FAIL:", error)
    if not ERRORS:
        print(f"OK: integritas {len(packages)} paket bukti terdaftar")
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
