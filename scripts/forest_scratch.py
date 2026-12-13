"""Random Forest prediction written from scratch, without scikit-learn.

The trained forest is read from artifacts/forest.bin (exported by 04_train.py).
Each tree is a list of nodes. An internal node sends a game to the left child when
its feature value is <= the threshold, otherwise to the right child. A leaf stores the
share of positive (well received) training games that ended in it. The forest's
probability is the average of the leaf values over all trees (soft voting), which is
exactly what scikit-learn's RandomForestClassifier.predict_proba does.
"""
import struct
from pathlib import Path

NODE = struct.Struct("<iiidd")  # left, right, feature, threshold, positive share
LEAF = -1


def load_forest(path):
    data = Path(path).read_bytes()
    magic, n_features, n_trees = struct.unpack_from("<4sII", data, 0)
    if magic != b"ISF1":
        raise ValueError("not an Indie Signal forest file")
    offset, trees = 12, []
    for _ in range(n_trees):
        (count,) = struct.unpack_from("<I", data, offset)
        offset += 4
        trees.append([NODE.unpack_from(data, offset + i * NODE.size) for i in range(count)])
        offset += count * NODE.size
    return n_features, trees


def tree_predict(tree, row):
    node = 0
    while True:
        left, right, feature, threshold, positive = tree[node]
        if left == LEAF:
            return positive
        # scikit-learn compares float32 feature values with float64 thresholds.
        value = struct.unpack("<f", struct.pack("<f", row[feature]))[0]
        node = left if value <= threshold else right


def forest_predict_proba(trees, row):
    return sum(tree_predict(tree, row) for tree in trees) / len(trees)


def forest_predict(trees, row, threshold=0.5):
    return int(forest_predict_proba(trees, row) > threshold)
