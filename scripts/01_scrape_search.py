"""
Tahap 1 - Scraping halaman pencarian Steam untuk game bertag "Indie".

Mengambil daftar game yang dirilis dalam rentang tanggal tertentu beserta ringkasan
ulasan (persen positif & jumlah ulasan), harga, platform, dan ID tag.

Contoh:
    python scripts/01_scrape_search.py --start-date 2023-01-01 --end-date 2024-12-31
"""
import argparse
import csv
import gzip
import html
import json
import os
import re
from datetime import date, datetime

from steam_http import get

SEARCH_URL = "https://store.steampowered.com/search/results/"
INDIE_TAG = 492
PAGE_SIZE = 100

ROW_RE = re.compile(r'<a href="[^"]*"\s+data-ds-appid="(?P<appid>[^"]+)"(?P<body>.*?)</a>', re.S)


def search_page(start, delay):
    params = {
        "query": "", "start": start, "count": PAGE_SIZE, "tags": INDIE_TAG,
        "category1": 998,            # 998 = hanya "Games" (bukan DLC/soundtrack)
        "sort_by": "Released_DESC",  # urut dari rilis terbaru
        "infinite": 1, "cc": "us", "l": "english",
    }
    return get(SEARCH_URL, params=params, delay=delay).json()


def parse_date(text):
    text = (text or "").strip()
    for fmt in ("%b %d, %Y", "%d %b, %Y", "%B %d, %Y", "%d %B, %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None  # contoh: "Coming soon", "Q1 2025", "2024"


def parse_rows(results_html):
    rows = []
    for m in ROW_RE.finditer(results_html):
        appid, body = m.group("appid"), m.group("body")
        if not appid.isdigit():  # baris bundle berisi banyak appid -> dilewati
            continue
        title = re.search(r'<span class="title">(.*?)</span>', body, re.S)
        released = re.search(r'search_released[^>]*>\s*(.*?)\s*</div>', body, re.S)
        tagids = re.search(r'data-ds-tagids="\[([^\]]*)\]"', body)
        price = re.search(r'data-price-final="(\d+)"', body)
        discount = re.search(r'data-discount="(\d+)"', body)
        tooltip = re.search(r'data-tooltip-html="([^"]+)"', body)

        review_label = review_pct = review_count = None
        if tooltip:
            tip = html.unescape(html.unescape(tooltip.group(1)))
            parts = re.match(r"([^<]+)<br>(\d+)% of the ([\d,]+) user reviews", tip)
            if parts:
                review_label = parts.group(1).strip()
                review_pct = int(parts.group(2))
                review_count = int(parts.group(3).replace(",", ""))

        released_text = html.unescape(released.group(1)).strip() if released else ""
        d = parse_date(released_text)
        rows.append({
            "appid": int(appid),
            "name": html.unescape(title.group(1)).strip() if title else "",
            "release_text": released_text,
            "release_date": d.isoformat() if d else "",
            "platform_win": int("platform_img win" in body),
            "platform_mac": int("platform_img mac" in body),
            "platform_linux": int("platform_img linux" in body),
            "price_final_cents": int(price.group(1)) if price else "",
            "discount_pct": int(discount.group(1)) if discount else "",
            "tag_ids": tagids.group(1).replace(",", "|") if tagids else "",
            "review_label": review_label or "",
            "review_pct": review_pct if review_pct is not None else "",
            "review_count": review_count if review_count is not None else "",
        })
    return rows


def last_date_on_page(start, delay):
    rows = parse_rows(search_page(start, delay)["results_html"])
    dates = [r["release_date"] for r in rows if r["release_date"]]
    return date.fromisoformat(min(dates)) if dates else None


def find_start_offset(end_date, total, delay):
    """Binary search offset halaman pertama yang memuat game rilis <= end_date."""
    lo, hi = 0, total // PAGE_SIZE
    while lo < hi:
        mid = (lo + hi) // 2
        d = last_date_on_page(mid * PAGE_SIZE, delay)
        if d is None or d > end_date:
            lo = mid + 1
        else:
            hi = mid
    return max(0, (lo - 1)) * PAGE_SIZE  # mundur 1 halaman agar tidak ada yang terlewat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-date", default="2023-01-01")
    ap.add_argument("--end-date", default="2024-12-31")
    ap.add_argument("--out", default="data/raw/search_indie.csv")
    ap.add_argument("--pages-dir", default="data/raw/search_pages")
    ap.add_argument("--delay", type=float, default=1.6)
    ap.add_argument("--max-pages", type=int, default=0, help="0 = tanpa batas (untuk uji coba isi mis. 3)")
    a = ap.parse_args()

    start_date, end_date = date.fromisoformat(a.start_date), date.fromisoformat(a.end_date)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    os.makedirs(a.pages_dir, exist_ok=True)

    total = search_page(0, a.delay)["total_count"]
    print(f"Total game Indie di Steam: {total}")
    offset = find_start_offset(end_date, total, a.delay)
    print(f"Mulai dari offset {offset} (rilis <= {end_date})")

    seen, n_pages, n_kept = set(), 0, 0
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        writer = None
        while offset < total:
            data = search_page(offset, a.delay)
            stamp = datetime.now().strftime("%Y%m%d")
            with gzip.open(os.path.join(a.pages_dir, f"page_{offset:06d}_{stamp}.json.gz"), "wt", encoding="utf-8") as g:
                json.dump(data, g)  # simpan halaman mentah sebagai bukti/jejak audit
            rows = parse_rows(data["results_html"])
            if not rows:
                break
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) + ["scraped_at"])
                writer.writeheader()
            for r in rows:
                if r["appid"] in seen or not r["release_date"]:
                    continue
                d = date.fromisoformat(r["release_date"])
                if start_date <= d <= end_date:
                    seen.add(r["appid"])
                    r["scraped_at"] = datetime.now().isoformat(timespec="seconds")
                    writer.writerow(r)
                    n_kept += 1
            n_pages += 1
            dates = [r["release_date"] for r in rows if r["release_date"]]
            oldest = min(dates) if dates else "?"
            print(f"  halaman offset={offset:6d} | tertua={oldest} | total tersimpan={n_kept}")
            # Berhenti hanya jika SEMUA game di halaman lebih tua dari start_date.
            # (Kadang ada 1-2 game "nyasar" bertanggal lama, mis. rilis ulang, di tengah urutan.)
            if dates and date.fromisoformat(max(dates)) < start_date:
                break
            if a.max_pages and n_pages >= a.max_pages:
                print("  (berhenti: --max-pages tercapai)")
                break
            offset += PAGE_SIZE

    print(f"Selesai: {n_kept} game tersimpan ke {a.out}")


if __name__ == "__main__":
    main()
