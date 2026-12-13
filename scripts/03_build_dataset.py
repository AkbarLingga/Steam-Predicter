"""
Tahap 3 - Menggabungkan hasil scraping (tahap 1) dan detail game (tahap 2) menjadi satu
dataset tabular siap EDA: data/processed/steam_indie_dataset.csv

Catatan etika (UU PDP): banyak developer indie adalah perorangan, jadi nama developer dan
publisher TIDAK disimpan. Yang disimpan hanya ID hash-nya (untuk fitur seperti
"jumlah game developer" atau "self-published").
"""
import argparse
import hashlib
import html
import json
import os
import re

import pandas as pd

from steam_http import get

TAGS_URL = "https://store.steampowered.com/tagdata/populartags/english"


def strip_html(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def hash_id(names):
    key = "|".join(sorted(n.strip().lower() for n in (names or []) if n))
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:10] if key else ""


def count_languages(s):
    s = strip_html((s or "").split("languages with full audio support")[0])
    langs = [x.strip(" *") for x in s.split(",") if x.strip(" *")]
    audio = (s or "").count("*")
    return len(langs), audio


def flatten(appid, d):
    price = d.get("price_overview") or {}
    rel = d.get("release_date") or {}
    n_lang, n_audio = count_languages(d.get("supported_languages"))
    devs, pubs = d.get("developers") or [], d.get("publishers") or []
    # The shared archive is sanitized (scripts/sanitize_raw.py): names are replaced by their hash.
    dev_id = d["developers_hash"] if "developers_hash" in d else hash_id(devs)
    pub_id = d["publishers_hash"] if "publishers_hash" in d else hash_id(pubs)
    has_devs = d["has_developers"] if "has_developers" in d else bool(devs)
    return {
        "appid": appid,
        "type": d.get("type"),
        "is_free": int(bool(d.get("is_free"))),
        "price_initial_usd": (price.get("initial") or 0) / 100 if price else (0.0 if d.get("is_free") else None),
        "required_age": pd.to_numeric(d.get("required_age"), errors="coerce"),
        "n_languages": n_lang,
        "n_audio_languages": n_audio,
        "n_screenshots": len(d.get("screenshots") or []),
        "n_movies": len(d.get("movies") or []),
        "n_achievements": (d.get("achievements") or {}).get("total", 0),
        "n_dlc": len(d.get("dlc") or []),
        "controller_support": d.get("controller_support") or "none",
        "has_website": int(bool(d.get("website"))),
        "short_desc_len": len(d.get("short_description") or ""),
        "about_len": len(strip_html(d.get("about_the_game"))),
        "pc_req_len": len(strip_html((d.get("pc_requirements") or {}).get("minimum", "")
                                     if isinstance(d.get("pc_requirements"), dict) else "")),
        "genres": "|".join(dict.fromkeys(g["description"] for g in d.get("genres") or [])),
        "categories": "|".join(dict.fromkeys(c["description"] for c in d.get("categories") or [])),
        "content_descriptor_ids": "|".join(str(x) for x in (d.get("content_descriptors") or {}).get("ids") or []),
        "developer_id": dev_id,
        "publisher_id": pub_id,
        "self_published": int(has_devs and dev_id == pub_id),
        "release_date_detail": rel.get("date", ""),
        "total_reviews_all_lang": (d.get("recommendations") or {}).get("total"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--search-csv", default="data/raw/search_indie.csv")
    ap.add_argument("--details", default="data/raw/appdetails.jsonl")
    ap.add_argument("--tags-cache", default="data/raw/tag_names.json")
    ap.add_argument("--out", default="data/processed/steam_indie_dataset.csv")
    a = ap.parse_args()

    if not os.path.exists(a.tags_cache):
        tags = get(TAGS_URL).json()
        with open(a.tags_cache, "w", encoding="utf-8") as f:
            json.dump(tags, f)
    with open(a.tags_cache, encoding="utf-8") as f:
        tag_names = {t["tagid"]: t["name"] for t in json.load(f)}

    search = pd.read_csv(a.search_csv)
    rows = []
    with open(a.details, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["success"] and rec["data"]:
                rows.append(flatten(rec["appid"], rec["data"]))
    details = pd.DataFrame(rows)

    df = search.merge(details, on="appid", how="inner")
    df = df[df["type"] == "game"].drop(columns=["type"])
    df["tags"] = df["tag_ids"].fillna("").astype(str).apply(
        lambda s: "|".join(tag_names.get(int(t), f"tag_{t}") for t in s.split("|") if t.strip().isdigit()))
    df["release_date"] = pd.to_datetime(df["release_date"])
    df["release_year"] = df["release_date"].dt.year
    df["release_month"] = df["release_date"].dt.month
    df["release_dayofweek"] = df["release_date"].dt.day_of_week

    # Target utama: game "diterima baik" = >= 80% ulasan positif (setara label Very Positive ke atas)
    df["target_well_received"] = (pd.to_numeric(df["review_pct"]) >= 80).astype(int)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    df.to_csv(a.out, index=False)
    print(f"Dataset: {df.shape[0]} baris x {df.shape[1]} kolom -> {a.out}")
    print("Distribusi target_well_received:")
    print(df["target_well_received"].value_counts(normalize=True).round(3).to_string())


if __name__ == "__main__":
    main()
