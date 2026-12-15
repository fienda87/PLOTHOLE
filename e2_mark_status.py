"""Tandai status tiap folder run E2 di meta.json (1x jalan, idempoten)."""
import json, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

base = r"C:\Users\acerr\Documents\skripsi-pothole\data"
mark = {
    "datar_0p50m_165908": ("pilot-e2", "batch 1, 16:59, tanpa extended disparity (protokol 0,5 m dilanggar); sigma 1 px 2,05 mm"),
    "datar_0p70m_165557": ("pilot-e2", "batch 1, 16:58, valid; sigma 1 px 2,71 mm, drift -3 mm"),
    "datar_0p90m_165944": ("pilot-e2", "batch 1, 17:00, valid tapi sigma 6,49 mm > t_hole 5 mm; drift +15 mm"),
    "datar_0p50m_171020": ("invalid", "camera bergerak: drift +161 mm, sigma 46 mm; protokol 0,5 m juga dilanggar"),
    "datar_0p70m_170856": ("invalid", "drift +14 mm, sigma 4,79 mm (1,8x batch 1); tidak dipakai"),
    "datar_0p90m_171056": ("invalid", "sigma 2,42 mm < 0,7 m, non-fisik; z 942 mm vs label 900 mm; ditolak"),
}

for name, (status, reason) in mark.items():
    p = os.path.join(base, name, "meta.json")
    if not os.path.exists(p):
        print("missing:", p)
        continue
    meta = json.load(open(p, encoding="utf-8"))
    if meta.get("status") == status and meta.get("status_reason") == reason:
        print("skip (sudah):", name)
        continue
    meta["status"] = status
    meta["status_reason"] = reason
    meta["status_set"] = "2026-12-15"
    with open(p, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"{name:<22} -> {status}")
