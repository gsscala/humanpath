# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scikit-learn"]
# ///
"""Measure how easily a classifier tells a generator from real people.

    uv run benchmark/scrolling/score.py balabit humanpath human

Add ``--with torch`` before the script and ``--neural`` after it for the network.

Reports ROC AUC: 0.5 means indistinguishable, 1.0 always caught. The stronger of two
classifiers counts. The interval resamples people.
"""

from __future__ import annotations

import argparse

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from timing import features
from work import load_scrolls, load_tasks

CLASSIFIERS = (
    lambda: HistGradientBoostingClassifier(random_state=0),
    lambda: RandomForestClassifier(
        300, min_samples_leaf=3, max_features=0.3, n_jobs=2, random_state=0
    ),
)


def table(recordings, notches) -> np.ndarray:
    """Measure every scroll. Trees need a number where a short scroll has no value."""
    rows = [list(features(*pair).values()) for pair in zip(recordings, notches)]
    return np.nan_to_num(np.array(rows), nan=-1.0)


def match_speed(fake, real) -> list:
    """Stretch time so that each scroll takes as long as in reality."""
    matched = []
    for ours, theirs in zip(fake, real):
        factor = theirs[-1][0] - theirs[0][0]
        factor /= max(0.001, ours[-1][0] - ours[0][0])
        matched.append([[time * factor, amount] for time, amount in ours])
    return matched


def separability(real, fake, notches, users):
    """Cross-validated AUC without testing on people seen in training, and interval."""
    data = np.vstack([table(real, notches), table(fake, notches)])
    label = np.repeat([1, 0], len(real))
    groups = np.concatenate([users, users])
    candidates = []
    for make in CLASSIFIERS:
        score = np.zeros(len(data))
        folds = GroupKFold(5, shuffle=True, random_state=0)
        for train, test in folds.split(data, label, groups):
            model = make().fit(data[train], label[train])
            score[test] = model.predict_proba(data[test])[:, 1]
        candidates.append(score)
    return max(with_interval(score, users) for score in candidates)


def with_interval(score, users) -> tuple[float, float, float]:
    """AUC of scores for real and then generated scrolling, and its 95% interval."""
    label = np.repeat([1, 0], len(users))
    groups = np.concatenate([users, users])
    rng = np.random.default_rng(0)
    members = [np.nonzero(groups == user)[0] for user in np.unique(users)]
    samples = []
    for _ in range(200):
        drawn = rng.integers(len(members), size=len(members))
        rows = np.concatenate([members[i] for i in drawn])
        samples.append(roc_auc_score(label[rows], score[rows]))
    low, high = np.percentile(samples, [2.5, 97.5])
    return roc_auc_score(label, score), low, high


def compare(real, fake, names) -> str:
    """Name the features whose typical values differ most, relative to their spread."""
    gap = np.nanmedian(fake, axis=0) - np.nanmedian(real, axis=0)
    spread = np.subtract(*np.nanpercentile(real, [75, 25], axis=0))
    gap /= np.where(spread > 0, spread, np.maximum(1e-9, np.nanstd(real, axis=0)))
    worst = np.argsort(-np.abs(gap))[:5]
    return ", ".join(f"{names[i]} {gap[i]:+.1f}" for i in worst)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("generators", nargs="+")
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--neural", action="store_true", help="use the network in neural.py instead"
    )
    parser.add_argument(
        "--match-speed",
        action="store_true",
        help="correct the average speed of every scroll first",
    )
    args = parser.parse_args()

    tasks = load_tasks(args.dataset)
    users = np.array([task["user"] for task in tasks])
    notches = [task["notches"] for task in tasks]
    everyone = load_scrolls(args.dataset, "real")
    names = list(features(everyone[0], notches[0]))
    for name in args.generators:
        fake = load_scrolls(args.dataset, name)[: args.limit]
        # Some tools do nothing if the target is already in view. Leave those tasks out.
        used = [index for index, recording in enumerate(fake) if recording]
        fake = [fake[index] for index in used]
        real = [everyone[index] for index in used]
        people = users[used]
        asked = [notches[index] for index in used]
        if args.match_speed:
            fake = match_speed(fake, real)
        if args.neural:
            from neural import neural_scores

            result = with_interval(neural_scores(real, fake, asked, people), people)
        else:
            result = separability(real, fake, asked, people)
        auc, low, high = result
        print(
            f"{args.dataset:8} {name:24}{auc:.3f} [{low:.3f}, {high:.3f}] "
            f"n={len(fake)} "
            f"largest gaps: {compare(table(real, asked), table(fake, asked), names)}",
            flush=True,
        )


if __name__ == "__main__":
    main()
