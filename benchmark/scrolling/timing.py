"""What a website can measure about a scroll."""

from __future__ import annotations

import numpy as np

FRAME = 1 / 60  # Browsers deliver at most one wheel event per frame.
STROKE_BREAK = 0.15  # Seconds in which the finger returns to the front of the wheel.


def frames(recording) -> tuple[np.ndarray, np.ndarray]:
    """Frame number and direction of every wheel event, at most one for each frame.

    How far each event moves the page is dropped, because it depends on the mouse and the
    settings of the system. That favors tools which send odd amounts.
    """
    start = recording[0][0]
    merged: dict[int, float] = {}
    for time, amount in recording:
        frame = int((time - start) / FRAME + 1e-6)
        merged[frame] = merged.get(frame, 0) + amount
    kept = [(frame, np.sign(total)) for frame, total in merged.items() if total]
    kept = kept or [(0, 1.0)]
    times, steps = zip(*sorted(kept))
    return np.array(times), np.array(steps)


def features(recording, notches: int) -> dict[str, float]:
    times, steps = frames(recording)
    steps = steps * np.sign(notches)
    gaps = np.diff(times) * FRAME
    if not len(gaps):
        gaps = np.array([0.0])
    logs = np.log(np.maximum(gaps, FRAME))
    breaks = np.nonzero(gaps > STROKE_BREAK)[0]
    strokes = np.diff([0, *(breaks + 1), len(gaps) + 1])
    change = np.diff(logs) if len(logs) > 1 else np.array([0.0])
    middle = logs - logs.mean()
    half = len(gaps) // 2
    found = {
        "duration": gaps.sum(),
        "events": len(times),
        "events per notch": len(times) / abs(notches),
        "speed": abs(notches) / max(FRAME, gaps.sum()),
        "reversals": np.count_nonzero(np.diff(steps)),
        "backward": np.mean(steps < 0),
        "starts backward": float(steps[0] < 0),
        "ends backward": float(steps[-1] < 0),
        "gap mean": logs.mean(),
        "gap spread": logs.std(),
        "single frames": np.mean(gaps < 1.5 * FRAME),
        "distinct gaps": len(np.unique(np.diff(times))) / len(gaps),
        "same gap again": np.mean(np.abs(change) < 1e-6),
        "gap change": np.abs(change).mean(),
        "gap memory": np.mean(middle[1:] * middle[:-1]) if len(logs) > 1 else 0.0,
        "strokes": len(strokes),
        "stroke length": strokes.mean(),
        "longest stroke": strokes.max(),
        "last stroke": strokes[-1],
        "slowing down": logs[half:].mean() - logs[: max(1, half)].mean(),
        "longest gap at": np.argmax(gaps) / len(gaps),
        "shortest gap at": np.argmin(gaps) / len(gaps),
    }
    for share in (0, 10, 25, 50, 75, 90, 100):
        found[f"gap {share}%"] = np.percentile(gaps, share)
    for index in range(4):
        inside = index < len(gaps)
        found[f"gap {index + 1}"] = gaps[index] if inside else np.nan
        found[f"gap -{index + 1}"] = gaps[-1 - index] if inside else np.nan
    return found
