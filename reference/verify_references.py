"""Check archived PDF hashes and report unreviewed RIS metadata as pending."""
import hashlib
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent / "citation"
folders = sorted(p for p in ROOT.iterdir() if p.is_dir())
errors = []
pending = []
for folder in folders:
    metadata = folder / "README.md"
    if not metadata.exists():
        errors.append(f"metadata missing: {folder.name}")
        continue
    content = metadata.read_text(encoding="utf-8")
    for field in ("Penulis (RIS)", "Tahun (RIS)", "Judul", "Dokumen arsip"):
        if not re.search(rf"^- {re.escape(field)}:", content, re.MULTILINE) and field != "Judul":
            errors.append(f"metadata field missing ({field}): {folder.name}")
    if "Status: METADATA_RIS_BELUM_DIVERIFIKASI" in content:
        pending.append(folder.name)
    elif not re.search(r"^Status: METADATA_DAN_SUMBER_DIVERIFIKASI$", content, re.MULTILINE):
        errors.append(f"unknown verification status: {folder.name}")
    match = re.search(r"- Dokumen arsip: (.+?) \(SHA-256 ([0-9a-f]{64})\)", content)
    if not match:
        errors.append(f"PDF/hash missing: {folder.name}")
        continue
    pdf = folder / match[1]
    if not pdf.exists() or hashlib.sha256(pdf.read_bytes()).hexdigest() != match[2]:
        errors.append(f"PDF hash mismatch: {folder.name}")
for error in errors:
    print("FAIL:", error)
print(f"Arsip PDF cocok: {len(folders) - len(errors)}/{len(folders)}; metadata/sumber pending: {len(pending)}")
if pending:
    print("PENDING: periksa metadata terhadap PDF asli dan sumber penerbit; hash hanya membuktikan integritas salinan.")
sys.exit(1 if errors else 2 if pending else 0)
