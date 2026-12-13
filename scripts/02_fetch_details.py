"""
Tahap 2 - Mengambil detail tiap game lewat Steam Store API (appdetails).

Bisa dihentikan (Ctrl+C) dan dilanjutkan kapan saja: appid yang sudah diambil dilewati.

Contoh:
    python scripts/02_fetch_details.py --min-reviews 20 --sample 4000
"""
import argparse
import json
import os
from datetime import datetime

import pandas as pd

from steam_http import get

DETAILS_URL = "https://store.steampowered.com/api/appdetails"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--search-csv", default="data/raw/search_indie.csv")
    ap.add_argument("--out", default="data/raw/appdetails.jsonl")
    ap.add_argument("--min-reviews", type=int, default=20,
                    help="hanya game dengan ulasan >= nilai ini (agar persen positif stabil)")
    ap.add_argument("--sample", type=int, default=0, help="0 = semua; selain itu ambil sampel acak")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--delay", type=float, default=1.6)
    a = ap.parse_args()

    df = pd.read_csv(a.search_csv)
    df = df[pd.to_numeric(df["review_count"], errors="coerce") >= a.min_reviews]
    if a.sample and len(df) > a.sample:
        df = df.sample(n=a.sample, random_state=a.seed)
    appids = df["appid"].astype(int).tolist()

    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as f:
            done = {json.loads(line)["appid"] for line in f if line.strip()}
    todo = [x for x in appids if x not in done]
    print(f"Kandidat: {len(appids)} | sudah ada: {len(appids) - len(todo)} | akan diambil: {len(todo)}")
    print(f"Perkiraan waktu: ~{len(todo) * a.delay / 60:.0f} menit")

    with open(a.out, "a", encoding="utf-8") as f:
        for i, appid in enumerate(todo, 1):
            r = get(DETAILS_URL, params={"appids": appid, "cc": "us", "l": "english"}, delay=a.delay)
            payload = (r.json() or {}).get(str(appid), {})
            f.write(json.dumps({
                "appid": appid,
                "fetched_at": datetime.now().isoformat(timespec="seconds"),
                "success": payload.get("success", False),
                "data": payload.get("data"),
            }) + "\n")
            f.flush()
            if i % 25 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} selesai")


if __name__ == "__main__":
    main()
