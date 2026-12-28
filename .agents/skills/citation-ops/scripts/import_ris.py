"""Archive working RIS metadata and available local PDFs without claiming verification."""
from __future__ import annotations

import hashlib
import re
import shutil
import sys
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
RIS = ROOT / "reference" / "source" / "refs-terpakai.ris"
OUT = ROOT / "reference" / "citation"


def slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def records(text: str):
    current: dict[str, list[str]] = {}
    for line in text.splitlines():
        if line.startswith("ER  -"):
            if current:
                yield current
            current = {}
            continue
        match = re.match(r"^([A-Z0-9]{2})  - (.*)$", line)
        if match:
            current.setdefault(match[1], []).append(match[2])


def main(source_dir: Path) -> None:
    entries = list(records(RIS.read_text(encoding="utf-8-sig")))
    index = ["# Katalog sumber kerja", "", "Metadata diimpor dari RIS. Isi artikel dan DOI belum diverifikasi terhadap PDF/penerbit.", ""]
    present = 0
    for entry in entries:
        author = entry.get("AU", ["unknown"])[0].split(",", 1)[0]
        year = entry.get("PY", ["unknown"])[0]
        title = entry.get("TI", ["unknown"])[0]
        key = slug(f"{author}-{year}-{title[:35]}")
        folder = OUT / key
        if folder.exists():
            raise FileExistsError(f"Refusing to overwrite {folder}")
        folder.mkdir(parents=True)
        source_name = entry.get("L1", [""])[0]
        source_file = source_dir / source_name if source_name else None
        archived = "tidak tersedia"
        if source_file and source_file.is_file():
            destination = folder / source_file.name
            shutil.copy2(source_file, destination)
            digest = hashlib.sha256(destination.read_bytes()).hexdigest()
            archived = f"{destination.name} (SHA-256 {digest})"
            present += 1
        fields = [
            f"# {title}", "",
            "Status: METADATA_RIS_BELUM_DIVERIFIKASI", "",
            f"- Penulis (RIS): {'; '.join(entry.get('AU', []))}",
            f"- Tahun (RIS): {year}",
            f"- Terbitan (RIS): {entry.get('T2', ['tidak ada'])[0]}",
            f"- DOI (RIS): {entry.get('DO', ['tidak ada'])[0]}",
            f"- URL (RIS): {entry.get('UR', ['tidak ada'])[0]}",
            f"- Dokumen arsip: {archived}",
            "- Halaman pendukung klaim: belum dicatat", "",
            "Periksa PDF asli dan laman penerbit sebelum memakai metadata ini untuk klaim atau daftar pustaka final.",
        ]
        (folder / "README.md").write_text("\n".join(fields) + "\n", encoding="utf-8")
        index.append(f"- [{title}]({key}/README.md) — {year}; PDF {'ada' if archived != 'tidak tersedia' else 'belum ada'}")
    (OUT / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"RIS: {len(entries)}; PDF arsip tersedia: {present}; metadata terverifikasi: 0")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python import_ris.py <directory-containing-PDFs>")
    main(Path(sys.argv[1]))
