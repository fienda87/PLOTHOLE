"""Read-only structural checks for the modular thesis manuscript."""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[4]
MANUSCRIPT = ROOT / "thesis" / "manuscript"
ASSETS = ROOT / "thesis" / "assets"
LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
INDEX_LINK = re.compile(r"\[[^\]]+\]\(([^)]+\.md)\)")
SECTION = re.compile(r"^([123]\.\d+(?:\.\d+)?)_.*\.md$")
errors = []


def fail(message: str) -> None:
    errors.append(message)


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def check_links(path: Path) -> None:
    for raw in LINK.findall(text(path)):
        target = unquote(raw.split("#", 1)[0].strip("<>"))
        if not target or "://" in target or target.startswith(("mailto:", "data:", "C:\\")):
            continue
        if not (path.parent / target).exists():
            fail(f"tautan rusak: {path.relative_to(ROOT)} -> {target}")


def main() -> int:
    if not MANUSCRIPT.is_dir():
        fail("direktori naskah hilang")
        return 1
    section_files = sorted(p for p in MANUSCRIPT.glob("[123].*.md") if SECTION.match(p.name))
    expected = {
        "1": set(range(1, 7)),
        "2": set(range(1, 13)),
        "3": set(range(1, 6)),
    }
    for chapter, numbers in expected.items():
        actual = {int(p.name.split("_", 1)[0].split(".")[1]) for p in section_files if p.name.startswith(chapter + ".")}
        if actual != numbers:
            fail(f"subbab Bab {chapter}: {sorted(actual)} != {sorted(numbers)}")
        if not (MANUSCRIPT / f"BAB_{chapter}.md").exists():
            fail(f"indeks BAB_{chapter}.md hilang")
    for parent, children in {"2.5": {1, 2, 3}, "2.7": set(range(1, 6)), "2.11": set(range(1, 6)), "3.3": set(range(1, 13))}.items():
        actual = {int(p.name.split("_", 1)[0].split(".")[2]) for p in section_files if p.name.startswith(parent + ".")}
        if actual != children:
            fail(f"anak subbab {parent}: {sorted(actual)} != {sorted(children)}")

    index = MANUSCRIPT / "DAFTAR_ISI.md"
    if not index.exists():
        fail("DAFTAR_ISI.md hilang")
    else:
        links = INDEX_LINK.findall(text(index))
        linked_sections = [name for name in links if SECTION.match(name)]
        expected_names = {p.name for p in section_files}
        if set(linked_sections) != expected_names or len(linked_sections) != len(expected_names):
            fail("indeks utama tidak cocok 1:1 dengan berkas subbab")
        for path in section_files:
            first = text(path).splitlines()[0]
            number = path.name.split("_", 1)[0]
            if not re.match(r"^#{2,3} " + re.escape(number) + r"\b", first):
                fail(f"judul bagian tidak cocok: {path.name}")
        for chapter in "123":
            chapter_text = text(MANUSCRIPT / f"BAB_{chapter}.md")
            names = [p.name for p in section_files if p.name.startswith(chapter + ".")]
            for name in names:
                if chapter_text.count(f"({name})") != 1:
                    fail(f"indeks Bab {chapter} tidak memuat {name} tepat sekali")

    checked = [ROOT / "AGENTS.md", ROOT / "thesis" / "AGENTS.md", ROOT / "guide" / "AGENTS.md", ROOT / "reference" / "AGENTS.md", ROOT / ".agents" / "AGENTS.md"]
    checked += list((ROOT / ".agents" / "rules").glob("*.md"))
    checked += list((ROOT / ".agents" / "skills").glob("*/SKILL.md"))
    checked += list(MANUSCRIPT.glob("*.md"))
    checked += [ROOT / "README.md", ROOT / "guide" / "README.md", ROOT / "reference" / "README.md", ROOT / "reference" / "citation" / "INDEX.md"]
    for path in checked:
        if not path.exists():
            fail(f"berkas wajib hilang: {path.relative_to(ROOT)}")
            continue
        check_links(path)
        if path.name == "AGENTS.md" or path.parent.name == "rules" or path.name == "SKILL.md":
            if path.stat().st_size >= 24000:
                fail(f"kontrak >= 24000 bita: {path.relative_to(ROOT)}")

    image_refs = set()
    for path in MANUSCRIPT.glob("[123].*.md"):
        image_refs.update(re.findall(r"\.\./assets/images/(image\d+\.(?:png|jpg))", text(path)))
    actual_images = {p.name for p in (ASSETS / "images").glob("image*.*")}
    if image_refs != actual_images or len(actual_images) != 21:
        fail(f"aset gambar: {len(image_refs)} dirujuk, {len(actual_images)} tersedia; diharapkan 21")
    for label, filename, expected_count in (("Gambar", "DAFTAR_GAMBAR.md", 21), ("Tabel", "DAFTAR_TABEL.md", 9)):
        items = []
        for line in text(MANUSCRIPT / filename).splitlines():
            match = re.match(rf"^- \[({label} ([123])\.(\d+) .+)\]\(([^)]+\.md)\)$", line)
            if match:
                caption, chapter, number, section_name = match.groups()
                items.append((int(chapter), int(number)))
                if caption not in text(MANUSCRIPT / section_name).splitlines():
                    fail(f"caption {label} tidak cocok: {section_name}")
        if len(items) != expected_count or len(set(items)) != len(items):
            fail(f"daftar {label}: {len(items)} entri atau nomor duplikat; diharapkan {expected_count}")
        for chapter in sorted({item[0] for item in items}):
            numbers = [number for item_chapter, number in items if item_chapter == chapter]
            if numbers != list(range(1, len(numbers) + 1)):
                fail(f"nomor {label} Bab {chapter} tidak berurutan")
    digest_file = ASSETS / "manifest.sha256"
    if not digest_file.exists():
        fail("manifest hash gambar hilang")
    else:
        for line in text(digest_file).splitlines():
            digest, relative = line.split("  ", 1)
            path = ASSETS / relative
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                fail(f"hash gambar tidak cocok: {relative}")

    bibliography = text(MANUSCRIPT / "DAFTAR_PUSTAKA.md")
    pending_bibliography = "Status: belum tersinkron" in bibliography
    if not pending_bibliography:
        author = r"[A-ZÀ-ÖØ-Þ][A-Za-zÀ-žÀ-ÖØ-öø-ÿ'-]+"
        year = r"(?:19|20)\d{2}[a-z]?"
        citations = set()
        for path in section_files:
            prose = text(path)
            narrative = re.findall(rf"\b({author})(?:\s+(?:dkk\.|et\s+al\.))?\s*\(({year})", prose)
            parenthetical = re.findall(rf"\(({author})(?:\s+(?:dkk\.|et\s+al\.))?,\s*({year})", prose)
            citations.update((name.casefold(), date.casefold()) for name, date in narrative + parenthetical)
        entries = set()
        duplicate_entries = set()
        for line in bibliography.splitlines():
            match = re.match(rf"^\s*[-*]?\s*({author})\b[^\n]*?\(({year})\)", line)
            if match:
                key = (match[1].casefold(), match[2].casefold())
                if key in entries:
                    duplicate_entries.add(key)
                entries.add(key)
        if not citations or not entries:
            fail("sitasi atau entri daftar pustaka tidak dapat dibaca")
        else:
            for key in sorted(citations - entries):
                fail(f"sitasi tanpa pustaka: {key[0]} ({key[1]})")
            for key in sorted(entries - citations):
                fail(f"pustaka tidak disitasi: {key[0]} ({key[1]})")
            for key in sorted(duplicate_entries):
                fail(f"entri daftar pustaka duplikat: {key[0]} ({key[1]})")
    print(f"Subbab: {len(section_files)}; gambar: {len(actual_images)}; tautan dan hash diperiksa")
    if pending_bibliography:
        print("PENDING: paritas sitasi-daftar pustaka; sumber Google Doc masih berisi contoh template")
    else:
        print(f"Sitasi penulis-tahun: {len(citations)}; entri pustaka: {len(entries)}")
    for message in errors:
        print("FAIL:", message)
    return 1 if errors else 2 if pending_bibliography else 0


if __name__ == "__main__":
    sys.exit(main())
