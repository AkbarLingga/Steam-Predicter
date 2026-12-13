"""Train the Steam reception classifiers and export the forest for the from-scratch predictor (forest_scratch.py)."""
import hashlib
import json
import struct
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import FeatureHasher
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from build_game_profiles import DESIGN, SPECS, TARGET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts"
NUMERIC = ["price_initial_usd", "n_languages", "n_audio_languages", "n_screenshots", "n_movies",
           "n_achievements", "required_age", "has_website", "platform_mac", "platform_linux",
           "self_published"]
GENRES = ["Action", "Adventure", "RPG", "Strategy", "Casual", "Simulation",
          "Sports", "Racing", "Massively Multiplayer", "Early Access"]
SEED = 42


def export_forest(model, path):
    """Little-endian header (magic, input count, tree count), then sized node arrays."""
    with path.open("wb") as f:
        f.write(struct.pack("<4sII", b"ISF1", model.n_features_in_, len(model.estimators_)))
        for estimator in model.estimators_:
            tree = estimator.tree_
            f.write(struct.pack("<I", tree.node_count))
            for i in range(tree.node_count):
                weights = tree.value[i, 0]
                f.write(struct.pack("<iiidd", tree.children_left[i], tree.children_right[i],
                                    tree.feature[i], tree.threshold[i], weights[1] / weights.sum()))


def main():
    OUT.mkdir(exist_ok=True)
    source = ROOT / "data/processed/steam_indie_dataset.csv"
    df = pd.read_csv(source).sort_values(["release_date", "appid"]).reset_index(drop=True)
    assert df.appid.is_unique and (df.target_well_received == (df.review_pct >= 80)).all()
    df = df.merge(pd.read_csv(TARGET), on="appid", how="left", validate="one_to_one")
    x = df[NUMERIC + DESIGN + SPECS].copy()
    genre_lists = df.genres.fillna("").str.split("|")
    for name in GENRES:
        x[name] = genre_lists.map(lambda values: int(name in values))
    if x.isna().any().any():
        raise ValueError("Missing numeric values in frozen dataset")
    train = df.release_year == 2023
    test = df.release_year == 2024
    y = df.target_well_received
    months = df.loc[train, "release_month"].to_numpy()
    cv = [(np.flatnonzero(months <= m), np.flatnonzero((months > m) & (months <= m+3)))
          for m in (3, 6, 9)]
    rf_grid = {"n_estimators": [100, 200], "max_depth": [5, 10], "min_samples_leaf": [2, 8]}
    reports = {}
    output = {"models": reports, "features": list(x.columns), "genres": GENRES,
              "train": int(train.sum()), "test": int(test.sum()), "total": len(df),
              "positive": int(y.sum()), "sklearn": sklearn.__version__,
              "dataset_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "profiles_sha256": hashlib.sha256(TARGET.read_bytes()).hexdigest(),
              "description_mentions": {name: int(x[name].sum()) for name in DESIGN},
              "specs_known": {name: int(x[name].ge(0).sum()) for name in SPECS}}
    tags = FeatureHasher(n_features=64, input_type="string", alternate_sign=False).transform(
        df.tags.fillna("").map(lambda s: s.split("|") if s else [])).toarray()
    base = x.to_numpy()
    for name, model, grid, inputs in [
        ("Logistic Regression", make_pipeline(StandardScaler(), LogisticRegression(max_iter=1500)),
         {"logisticregression__C": [0.1, 1, 10]}, base),
        ("Decision Tree", DecisionTreeClassifier(random_state=SEED), {"max_depth": [3, 6, 10],
         "min_samples_leaf": [5, 20]}, base),
        ("Random Forest", RandomForestClassifier(random_state=SEED), rf_grid, base),
        ("Random Forest + tag", RandomForestClassifier(random_state=SEED), rf_grid,
         np.column_stack([base, tags]))]:
        search = GridSearchCV(model, grid, cv=cv, scoring="f1_macro", n_jobs=2, error_score="raise")
        search.fit(inputs[train], y[train])
        fitted = search.best_estimator_
        pred = fitted.predict(inputs[test])
        prob = fitted.predict_proba(inputs[test])[:, 1]
        train_pred = fitted.predict(inputs[train])
        train_prob = fitted.predict_proba(inputs[train])[:, 1]
        reports[name] = {"params": search.best_params_, "cv_f1_macro": search.best_score_,
                         "train_f1_macro": f1_score(y[train], train_pred, average="macro"),
                         "train_accuracy": accuracy_score(y[train], train_pred),
                         "train_roc_auc": roc_auc_score(y[train], train_prob),
                         "accuracy": accuracy_score(y[test], pred), "precision": precision_score(y[test], pred),
                         "recall": recall_score(y[test], pred), "f1_macro": f1_score(y[test], pred, average="macro"),
                         "roc_auc": roc_auc_score(y[test], prob), "confusion": confusion_matrix(y[test], pred).tolist()}
        if name == "Random Forest":
            export_forest(fitted, OUT / "forest.bin")
            # Same model in scikit-learn's own format, loaded by the Flask demo.
            joblib.dump({"model": fitted, "features": list(x.columns), "genres": GENRES},
                        OUT / "random_forest.joblib", compress=3)
            permutation = permutation_importance(fitted, inputs[test], y[test], scoring="f1_macro",
                                                 n_repeats=5, random_state=SEED, n_jobs=2)
            output["importance"] = dict(sorted(zip(x.columns, permutation.importances_mean),
                                               key=lambda p: -p[1]))
            output["parity_examples"] = [{"inputs": row.tolist(), "score": float(p)}
                                         for row, p in zip(inputs[test][::101], prob[::101])]
        print(name, reports[name], flush=True)
    (OUT / "results.json").write_text(json.dumps(output, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()

