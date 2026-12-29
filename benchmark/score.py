# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scikit-learn"]
# ///
"""Measure how easily a classifier tells a generator from real people.

    uv run benchmark/score.py adserp humanpath cursory human

Reports ROC AUC: 0.5 means indistinguishable, 1.0 always caught. Each generator is
observed both through a browser and with its points taken as events. The stronger of two
classifiers counts, and then the better observation, so generators are not punished for
their report rate. The interval resamples people. ``--limit`` compares fairly with slow
generators, since fewer movements make every generator look better.
"""

from __future__ import annotations

import argparse

import numpy as np
from kinematics import OBSERVERS, features
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from work import load_paths, load_tasks

CLASSIFIERS = (
    lambda: HistGradientBoostingClassifier(random_state=0),
    lambda: RandomForestClassifier(300, min_samples_leaf=3, n_jobs=-1, random_state=0),
)


def table(paths) -> np.ndarray:
    return np.array([list(features(*path.T).values()) for path in paths])


def separability(real, fake, users):
    """Cross-validated AUC without testing on people seen in training, and interval."""
    data = np.vstack([real, fake])
    label = np.repeat([1, 0], len(real))
    groups = np.concatenate([users, users])
    best, best_score = 0.0, None
    for make in CLASSIFIERS:
        score = np.zeros(len(data))
        for train, test in GroupKFold(5).split(data, label, groups):
            model = make().fit(data[train], label[train])
            score[test] = model.predict_proba(data[test])[:, 1]
        auc = roc_auc_score(label, score)
        if auc >= best:
            best, best_score = auc, score

    rng = np.random.default_rng(0)
    members = [np.nonzero(groups == user)[0] for user in np.unique(users)]
    samples = []
    for _ in range(200):
        drawn = rng.integers(len(members), size=len(members))
        rows = np.concatenate([members[i] for i in drawn])
        samples.append(roc_auc_score(label[rows], best_score[rows]))
    return best, *np.percentile(samples, [2.5, 97.5])


def compare(real, fake) -> str:
    """Name the features whose typical values differ most, relative to their spread."""
    names = list(features(np.arange(9.0), np.arange(9.0), np.arange(9.0)))
    gap = np.median(fake, axis=0) - np.median(real, axis=0)
    gap /= np.maximum(1e-9, np.subtract(*np.percentile(real, [75, 25], axis=0)))
    worst = np.argsort(-np.abs(gap))[:3]
    return ", ".join(f"{names[i]} {gap[i]:+.1f}" for i in worst)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("generators", nargs="+")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    users = np.array([task["user"] for task in load_tasks(args.dataset)])
    real = table(load_paths(args.dataset, "real")[: args.limit])
    for name in args.generators:
        paths = load_paths(args.dataset, name)[: args.limit]
        count = len(paths)
        results = []
        for observer, observe in OBSERVERS.items():
            rng = np.random.default_rng(0)
            fake = table(np.stack(observe(*path.T, rng), axis=1) for path in paths)
            auc, low, high = separability(real[:count], fake, users[:count])
            results.append((auc, low, high, observer, compare(real[:count], fake)))
        auc, low, high, observer, gaps = min(results)
        print(
            f"{args.dataset:9}{name:19}{auc:.3f} [{low:.3f}, {high:.3f}] "
            f"n={count} {observer:8} largest gaps: {gaps}",
            flush=True,
        )


if __name__ == "__main__":
    main()
