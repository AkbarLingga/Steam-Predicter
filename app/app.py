"""Indie Signal demo: Flask web app that serves the trained Random Forest.

Run from the project root:
    python app/app.py
then open http://127.0.0.1:5000
"""
import json
from pathlib import Path

import joblib
import numpy as np
from flask import Flask, jsonify, render_template, request

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"

# Checkbox attributes, grouped the way the form shows them.
STORY = {
    "story_focus": ("Berfokus pada cerita", "Deskripsi menonjolkan alur atau narasi."),
    "branching_story": ("Pilihan dan ending bercabang", "Keputusan pemain mengubah jalan cerita."),
    "lore": ("Lore dan world-building", "Dunia punya sejarah, kerajaan, atau kisah lingkungan."),
    "exploration": ("Eksplorasi bebas", "Pemain menjelajah dunia tanpa jalur tetap."),
    "open_world": ("Open world", "Satu dunia luas yang terbuka."),
    "side_quests": ("Side quest", "Misi sampingan di luar cerita utama."),
}
PLAY = {"single_player": "Single-player", "coop": "Co-op", "multiplayer": "Multiplayer",
        "controller": "Dukungan controller"}
REACH = {"platform_mac": "Rilis di macOS", "platform_linux": "Rilis di Linux",
         "has_website": "Punya situs resmi", "self_published": "Diterbitkan sendiri oleh developer"}

# Numeric inputs: label, default, min, max, step, hint. Bounds follow the sample range.
NUMBERS = {
    "price_initial_usd": ("Harga (USD)", 14.99, 0, 99.99, 0.01, "Isi 0 untuk game gratis."),
    "n_languages": ("Bahasa teks", 6, 0, 103, 1, "Jumlah bahasa antarmuka dan subtitle."),
    "n_audio_languages": ("Bahasa suara", 1, 0, 104, 1, "Isi 0 bila tanpa sulih suara."),
    "n_achievements": ("Achievement", 30, 0, 809, 1, "Pencapaian Steam di dalam game."),
    "n_screenshots": ("Gambar di halaman toko", 10, 0, 109, 1, "Screenshot yang dilihat pembeli di Steam."),
    "n_movies": ("Video trailer", 2, 0, 42, 1, "Video yang diputar di halaman Steam."),
}

# Minimum PC specs: label, options (value, text), default. -1 means "not stated".
SPECS = {
    "ram_gb": ("RAM", [("-1", "Tidak dicantumkan"), ("0.5", "512 MB"), ("1", "1 GB"), ("2", "2 GB"), ("4", "4 GB"),
                       ("6", "6 GB"), ("8", "8 GB"), ("12", "12 GB"), ("16", "16 GB"), ("32", "32 GB")], "8"),
    "storage_gb": ("Ruang penyimpanan", [("-1", "Tidak dicantumkan"), ("0.2", "200 MB"), ("0.5", "500 MB"), ("1", "1 GB"),
                                         ("2", "2 GB"), ("4", "4 GB"), ("8", "8 GB"), ("16", "16 GB"), ("32", "32 GB"),
                                         ("64", "64 GB"), ("100", "100 GB")], "8"),
    "vram_gb": ("Memori kartu grafis", [("-1", "Tidak dicantumkan"), ("0.5", "512 MB"), ("1", "1 GB"), ("2", "2 GB"),
                                        ("3", "3 GB"), ("4", "4 GB"), ("6", "6 GB"), ("8", "8 GB"), ("12", "12 GB"),
                                        ("16", "16 GB")], "2"),
    "cpu_cores": ("Inti prosesor", [("-1", "Tidak dicantumkan"), ("2", "2 inti"), ("4", "4 inti"), ("6", "6 inti"),
                                    ("8", "8 inti")], "4"),
    "dedicated_gpu": ("Jenis grafis", [("-1", "Tidak dicantumkan"), ("0", "Grafis terintegrasi cukup"),
                                       ("1", "Wajib kartu grafis terpisah")], "1"),
}
AGES = [("0", "Semua umur"), ("13", "13+"), ("17", "17+")]

app = Flask(__name__, static_folder="static", static_url_path="")
bundle = joblib.load(ART / "random_forest.joblib")
MODEL, FEATURES, GENRES = bundle["model"], bundle["features"], bundle["genres"]


def report():
    return json.loads((ART / "results.json").read_text(encoding="utf-8"))


def label(feature):
    for group in (STORY,):
        if feature in group:
            return group[feature][0]
    for group in (PLAY, REACH):
        if feature in group:
            return group[feature]
    if feature in NUMBERS:
        return NUMBERS[feature][0]
    if feature in SPECS:
        return SPECS[feature][0]
    return {"required_age": "Batas usia"}.get(feature, feature)


@app.template_filter("id_num")
def id_num(value, decimals=0):
    """Indonesian number format: 1.234,5"""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


@app.get("/")
def index():
    data = report()
    positive = {k: v for k, v in data["importance"].items() if v > 0}
    top = dict(list(positive.items())[:8])
    return render_template("studio.html", report=data, story=STORY, play=PLAY, reach=REACH, numbers=NUMBERS,
                           specs=SPECS, ages=AGES, top=top, peak=max(top.values()), label=label)


def validate(form):
    """Same rules as the form: numbers inside the sample range, known genres, 0/1 flags."""
    errors, values = {}, {}
    genres = form.getlist("genres[]")
    if any(g not in GENRES for g in genres):
        errors["genres"] = "Genre tidak dikenal."
    for key, (_, _, low, high, step, _) in NUMBERS.items():
        try:
            number = float(form[key])
            if step >= 1 and not number.is_integer():
                raise ValueError
            if not low <= number <= high:
                raise ValueError
            values[key] = number
        except (KeyError, ValueError):
            errors[key] = f"Isi angka {low}–{high}."
    for key, (_, options, _) in SPECS.items():
        try:
            number = float(form[key])
            if not -1 <= number <= max(float(v) for v, _ in options):
                raise ValueError
            values[key] = number
        except (KeyError, ValueError):
            errors[key] = "Pilihan tidak valid."
    age = form.get("required_age", "")
    if age not in {v for v, _ in AGES}:
        errors["required_age"] = "Pilihan tidak valid."
    else:
        values["required_age"] = float(age)
    for key in [*STORY, *PLAY, *REACH]:
        flag = form.get(key, "0")
        if flag not in {"0", "1", "true", "false"}:
            errors[key] = "Harus 0 atau 1."
        values[key] = float(flag in {"1", "true"})
    for genre in GENRES:
        values[genre] = float(genre in genres)
    return values, errors


@app.post("/prediksi")
def predict():
    values, errors = validate(request.form)
    if errors:
        return jsonify(errors=errors), 422
    row = np.array([[values[f] for f in FEATURES]])
    score = float(MODEL.predict_proba(row)[0, 1])
    return jsonify(score=score)


if __name__ == "__main__":
    app.run(debug=False)
