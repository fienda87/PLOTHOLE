"""Cek angka di draf naskah terhadap data/klaim-angka.json.

Pemakaian:
    python check_angka.py path\\ke\\draf.md

Aturan:
- Angka desimal memakai koma (gaya naskah), jadi token bertitik seperti 3.3.7
  dianggap nomor rujukan dan dilewati.
- Penanda {{N}}, {{preset}} diizinkan (diisi setelah E2).
- Tanggal, "hlm. 15", "(2.3)", "Tabel 3.4", "Gambar 3.1" dilewati.
- Angka yang tidak ada di ledger = pelanggaran, exit code 1.
"""
import json
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from pathlib import Path

LEDGER = Path(__file__).with_name("data") / "klaim-angka.json"

SKIP_PATTERNS = [
    r"\{\{[^}]*\}\}",                      # penanda
    r"\d{4}-\d{2}-\d{2}",                  # tanggal
    r"\d+\s*[–-]\s*\d+\s*(?:Des|Jan|Feb|Mar|Apr|Mei|Jun|Jul|Agu|Sep|Okt|Nov)\w*",  # rentang tanggal
    r"\b(?:19|20)\d{2}\b",               # tahun
    r"\d+\s*(?:Des|Jan|Feb|Mar|Apr|Mei|Jun|Jul|Agu|Sep|Okt|Nov)\w*",  # tanggal tunggal
    r"\([^)]*\b(?:19|20)\d{2}\b[^)]*\)",   # sitasi (Nama, 2026)
    r"hlm\.\s*\d+",                        # halaman
    r"\(\d+\.\d+\)",                       # label persamaan
    r"\b(?:Tabel|Gambar|Persamaan|Bab|Subbab)\s+\d+(?:\.\d+)*",
    r"\b\d+\.\d+(?:\.\d+)*\b",             # nomor subbab/persamaan bertitik
    r"(?m)^\|\s*\d+\s*\|",             # kolom nomor tabel
]
TOKEN = re.compile(r"(?<![A-Za-z0-9_])\d+(?:,\d+)?")


def normalisasi(token: str) -> float:
    return round(float(token.replace(",", ".")), 4)


def main(paths):
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    diizinkan = {round(float(a["nilai"]), 4) for a in ledger["angka"]}

    temuan = 0
    for p in map(Path, paths):
        teks = p.read_text(encoding="utf-8")
        for nomor_baris, baris in enumerate(teks.splitlines(), 1):
            bersih = baris
            for pola in SKIP_PATTERNS:
                bersih = re.sub(pola, " ", bersih)
            for tok in TOKEN.findall(bersih):
                nilai = normalisasi(tok)
                if nilai not in diizinkan:
                    temuan += 1
                    print(f"{p.name}:{nomor_baris}: {tok}  |  {baris.strip()[:90]}")

    if temuan:
        print(f"\n{temuan} angka tanpa sumber di ledger.")
        return 1
    print("semua angka ada di ledger.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        assert normalisasi("7,7") == 7.7
        assert normalisasi("30,9") == 30.9
        contoh = "lihat Persamaan (2.3), Tabel 3.4, N = {{N}}, 2026-12-09, hlm. 15"
        bersih = contoh
        for pola in SKIP_PATTERNS:
            bersih = re.sub(pola, " ", bersih)
        assert TOKEN.findall(bersih) == [], bersih
        print("selftest lulus")
        sys.exit(0)
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
