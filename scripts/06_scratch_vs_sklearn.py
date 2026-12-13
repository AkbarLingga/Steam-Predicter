"""Compare the from-scratch forest (forest_scratch.py) with scikit-learn on the 2024 test set."""
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from build_game_profiles import TARGET
from forest_scratch import forest_predict_proba, load_forest

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"


def main():
    bundle = joblib.load(ART / "random_forest.joblib")
    model, features, genres = bundle["model"], bundle["features"], bundle["genres"]
    df = pd.read_csv(ROOT / "data/processed/steam_indie_dataset.csv").merge(pd.read_csv(TARGET), on="appid")
    genre_lists = df.genres.fillna("").str.split("|")
    for name in genres:
        df[name] = genre_lists.map(lambda values: int(name in values))
    test = df[df.release_year == 2024]
    x = test[features].to_numpy(dtype=float)

    started = time.perf_counter()
    library = model.predict_proba(x)[:, 1]
    library_seconds = time.perf_counter() - started

    _, trees = load_forest(ART / "forest.bin")
    started = time.perf_counter()
    scratch = np.array([forest_predict_proba(trees, row) for row in x])
    scratch_seconds = time.perf_counter() - started

    report = {
        "test_games": len(x),
        "max_abs_difference": float(np.abs(library - scratch).max()),
        "same_class": int(((library > 0.5) == (scratch > 0.5)).sum()),
        "library_seconds": round(library_seconds, 3),
        "scratch_seconds": round(scratch_seconds, 3),
    }
    (ART / "scratch_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report)
    if report["max_abs_difference"] > 1e-9 or report["same_class"] != len(x):
        raise SystemExit("From-scratch forest disagrees with scikit-learn")


if __name__ == "__main__":
    main()
