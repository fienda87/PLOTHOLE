"""Rebuild figure and table lists from modular section captions."""
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
MANUSCRIPT = ROOT / "thesis" / "manuscript"
sections = sorted(
    MANUSCRIPT.glob("[123].*.md"),
    key=lambda p: tuple(int(x) for x in p.name.split("_", 1)[0].split(".")),
)
for label, filename in (("Gambar", "DAFTAR_GAMBAR.md"), ("Tabel", "DAFTAR_TABEL.md")):
    entries = [f"# Daftar {label}", "", "Nomor halaman ditetapkan pada build akhir.", ""]
    found = {}
    for path in sections:
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(rf"^{label} ([123])\.(\d+)\s", line)
            if match:
                key = (int(match[1]), int(match[2]))
                if key not in found or len(line) < len(found[key][0]):
                    found[key] = (line, path.name)
    for key in sorted(found):
        line, path = found[key]
        entries.append(f"- [{line}]({path})")
    (MANUSCRIPT / filename).write_text("\n".join(entries) + "\n", encoding="utf-8")
    print(f"{filename}: {len(entries) - 4} entri")
