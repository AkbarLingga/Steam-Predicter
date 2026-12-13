"""Bundle the project deliverables into PJBL_ML_[Kelas]_Kelompok[No]_RandomForest.zip.

Contoh:
    python scripts/make_package.py --kelas 3A --kelompok 5

Hanya berkas yang aman dibagikan yang dimasukkan: arsip API mentah yang sudah
disamarkan (scripts/sanitize_raw.py), bukan data/private.
"""
from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FILES = ["README.md", "requirements.txt"]  # ditambah semua *.pdf di direktori utama
DIRS = [
    "notebooks",
    "scripts",
    "app",
    "artifacts",
    "data/processed",
    "data/raw",
    "reports/figures",
]
# web/ (Laravel/PHP) dan inference/ (Rust) sengaja tidak ikut: ketentuan dosen
# mewajibkan Python, bahasa lain hanya dengan izin.
# private = arsip asli berisi e-mail; vendor/target/node_modules = hasil instal/build
SKIP_PARTS = {"__pycache__", ".ipynb_checkpoints", "private", "vendor", "node_modules", "target"}
SKIP_NAMES = {".env", "Thumbs.db", "desktop.ini"}
SKIP_SUFFIX = {".pyc"}


def safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "", text)


def collect() -> list[Path]:
    paths = [ROOT / f for f in FILES] + sorted(ROOT.glob("*.pdf"))
    for d in DIRS:
        for p in sorted((ROOT / d).rglob("*")):
            rel = p.relative_to(ROOT).parts
            if (
                p.is_file()
                and not (SKIP_PARTS & set(rel))
                and p.name not in SKIP_NAMES
                and p.suffix not in SKIP_SUFFIX
                # web/storage: hanya kerangka folder (.gitignore), bukan cache/log/sesi
                and not (rel[:2] == ("web", "storage") and p.name != ".gitignore")
            ):
                paths.append(p)
    missing = [p for p in paths if not p.exists()]
    if missing:
        raise SystemExit("Berkas tidak ditemukan: " + ", ".join(str(m.relative_to(ROOT)) for m in missing))
    return paths


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kelas", required=True)
    ap.add_argument("--kelompok", required=True)
    ap.add_argument("--out", default=str(ROOT))
    a = ap.parse_args()

    no = safe(a.kelompok)
    no = no.zfill(2) if no.isdigit() else no  # contoh dosen: Kelompok05
    name = f"PJBL_ML_{safe(a.kelas)}_Kelompok{no}_RandomForest"
    out = Path(a.out) / f"{name}.zip"
    paths = collect()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in paths:
            z.write(p, f"{name}/{p.relative_to(ROOT).as_posix()}")
    print(f"{out} ({len(paths)} berkas, {out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
