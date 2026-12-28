"""Split a Google Docs Markdown export into thesis section files once.

The source export is read-only. Existing destination files are never replaced.
"""
from __future__ import annotations

import base64
import re
import sys
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
MANUSCRIPT = ROOT / "thesis" / "manuscript"
ASSETS = ROOT / "thesis" / "assets" / "images"
SECTION = re.compile(r"^#{2,3}\s+\*{0,3}(?P<num>[123]\.\d+(?:\.\d+)?)\.?\s+(?P<title>.+?)\*{0,3}\s*$")
CHAPTER = re.compile(r"^\*\*BAB ([123])\*\*\s*$")
IMAGE = re.compile(r"^\[image(\d+)\]: <data:image/(png|jpeg);base64,([^>]+)>$")


def clean_title(raw: str) -> str:
    return re.sub(r"\*+\s*$", "", raw).strip().replace(r"\.", ".")


def filename(num: str, title: str) -> str:
    plain = unicodedata.normalize("NFKD", title)
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    plain = re.sub(r"[^A-Za-z0-9]+", "_", plain).strip("_")
    return f"{num}_{plain}.md"


def write_new(path: Path, content: str | bytes) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")


def main(source: Path) -> None:
    lines = source.read_text(encoding="utf-8-sig").splitlines()
    definitions = {}
    for line in lines:
        match = IMAGE.fullmatch(line)
        if match:
            definitions[match[1]] = ("jpg" if match[2] == "jpeg" else "png", match[3])

    chapters: dict[str, dict] = {}
    sections: list[dict] = []
    chapter = None
    section = None
    for line in lines:
        start = CHAPTER.fullmatch(line)
        if start:
            chapter = start[1]
            chapters[chapter] = {"intro": [], "sections": []}
            section = None
            continue
        if chapter == "3" and line.startswith("**BAB 4**"):
            break
        if chapter is None:
            continue
        match = SECTION.fullmatch(line)
        if match:
            num, title = match["num"], clean_title(match["title"])
            section = {"num": num, "title": title, "lines": []}
            sections.append(section)
            chapters[chapter]["sections"].append(section)
            continue
        if re.match(r"^!\[\]\[image\d+\]$", line):
            image_id = re.search(r"image(\d+)", line)[1]
            ext = definitions[image_id][0]
            line = f"![Ilustrasi dari naskah sumber](../assets/images/image{image_id}.{ext})"
        (section["lines"] if section else chapters[chapter]["intro"]).append(line)

    if set(chapters) != {"1", "2", "3"} or len(sections) < 30:
        raise ValueError("Chapter detection failed; no files written")
    used_images = {m for s in sections for line in s["lines"] for m in re.findall(r"image(\d+)\.(?:png|jpg)", line)}
    used_images.update(m for ch in chapters.values() for line in ch["intro"] for m in re.findall(r"image(\d+)\.(?:png|jpg)", line))
    targets = [MANUSCRIPT / filename(s["num"], s["title"]) for s in sections]
    targets += [MANUSCRIPT / f"BAB_{c}.md" for c in chapters]
    targets += [MANUSCRIPT / "DAFTAR_ISI.md"]
    targets += [ASSETS / f"image{i}.{definitions[i][0]}" for i in used_images]
    existing = [p for p in targets if p.exists()]
    if existing:
        raise FileExistsError(f"Destination is not empty: {existing[:3]}")

    for image_id in sorted(used_images, key=int):
        ext, encoded = definitions[image_id]
        write_new(ASSETS / f"image{image_id}.{ext}", base64.b64decode(encoded, validate=True))
    index = ["# Daftar Isi", "", "Snapshot modular Bab I–III. Nomor halaman mengikuti hasil kompilasi akhir.", ""]
    chapter_names = {"1": "PENDAHULUAN", "2": "TINJAUAN PUSTAKA", "3": "METODE PENELITIAN"}
    for number, info in chapters.items():
        entry = [f"# BAB {number} {chapter_names[number]}", ""]
        intro = info["intro"]
        if intro and re.match(r"^\*\*[A-Z ]+\*\*", intro[0]):
            intro = intro[1:]
        entry.extend(intro)
        entry += ["", "## Daftar Subbab", ""]
        index.append(f"## [BAB {number} {chapter_names[number]}](BAB_{number}.md)")
        for section in info["sections"]:
            name = filename(section["num"], section["title"])
            label = f"{section['num']} {section['title']}"
            link = f"[{label}]({name})"
            entry.append(("  - " if section["num"].count(".") == 2 else "- ") + link)
            index.append(("  - " if section["num"].count(".") == 2 else "- ") + link)
            level = "###" if section["num"].count(".") == 2 else "##"
            body = [f"{level} {label}", "", *section["lines"]]
            write_new(MANUSCRIPT / name, "\n".join(body))
        write_new(MANUSCRIPT / f"BAB_{number}.md", "\n".join(entry))
        index.append("")
    write_new(MANUSCRIPT / "DAFTAR_ISI.md", "\n".join(index))
    print(f"Created {len(sections)} section files, 3 chapter indices, and {len(used_images)} images")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python import_export.py <google-docs-export.md>")
    main(Path(sys.argv[1]))
