"""Describe a movement by the kinematic features that detectors rely on."""

from __future__ import annotations

import numpy as np
from recordings import FRAME, active_part, pin_gaps


def seen_by_browser(t, x, y, rng):
    """Observe a replayed trajectory as a web page does: once per frame, latest report."""
    clock = np.arange(0.0, t[-1] + 2 * FRAME, FRAME) + rng.uniform(0, FRAME)
    clock = np.concatenate([[0.0], clock])
    latest = np.searchsorted(t, clock, side="right") - 1
    x, y = x[latest], y[latest]
    moved = np.nonzero((np.diff(x) != 0) | (np.diff(y) != 0))[0]
    if len(moved) == 0:
        return clock[:2], x[:2], y[:2]
    window = slice(moved[0], moved[-1] + 2)
    return np.round(clock[window] - clock[moved[0]], 3), x[window], y[window]


def taken_as_events(t, x, y, rng):
    """Take the generated points themselves for the recorded events."""
    part = active_part(x, y)
    if part is None:
        return t[:2], x[:2], y[:2]
    t, x, y = pin_gaps(t[part], x[part], y[part])
    return np.round(t, 3), x, y


OBSERVERS = {"browser": seen_by_browser, "events": taken_as_events}


def features(t, x, y) -> dict[str, float]:
    """Summarize one movement, resampled to a common 60 Hz clock."""
    clock = np.arange(0.0, max(t[-1], 4 * FRAME) + FRAME, FRAME)
    x, y = np.round(np.interp(clock, t, x)), np.round(np.interp(clock, t, y))
    tx, ty = x[-1] - x[0], y[-1] - y[0]
    distance = max(5.0, np.hypot(tx, ty))
    along = ((x - x[0]) * tx + (y - y[0]) * ty) / distance**2
    lateral = ((y - y[0]) * tx - (x - x[0]) * ty) / distance**2
    dx, dy = np.diff(x), np.diff(y)
    steps = np.hypot(dx, dy)
    speed = steps / distance / FRAME
    accel = np.diff(speed) / FRAME
    count, top, path = len(speed), speed.max(), max(1.0, steps.sum())
    smooth = np.convolve(speed, [0.25, 0.5, 0.25], "same")
    inner = smooth[1:-1]
    peaks = (inner > smooth[:-2]) & (inner >= smooth[2:]) & (inner > 0.05 * top)
    heading = np.unwrap(np.arctan2(dy, dx)[speed > 0.1 * top])
    turn = np.diff(heading) if len(heading) > 2 else np.zeros(1)
    far = int(np.argmax(np.abs(lateral)))
    centered = speed - speed.mean()

    def reach(level: float) -> float:
        reached = along >= level
        return float(np.argmax(reached)) / count if reached.any() else 1.0

    return {
        "duration": count * FRAME,
        "peak_speed": top,
        "peak_time": np.argmax(speed) / count,
        "mean_speed": speed.mean(),
        "straightness": path / distance,
        "max_lateral": np.abs(lateral).max(),
        "signed_lateral": lateral[far],
        "lateral_time": far / count,
        "overshoot": along.max() - along[-1],
        "speed_peaks": peaks.sum(),
        "still_share": np.mean(speed == 0),
        "accel_sd": accel.std(),
        "jerk_sd": np.diff(accel).std(),
        "accel_asymmetry": accel.max() / max(1e-9, -accel.min()),
        "reach50": reach(0.5),
        "reach80": reach(0.8),
        "reach95": reach(0.95),
        "late_path": steps[count * 2 // 3 :].sum() / path,
        "turn_mean": np.abs(turn).mean(),
        "turn_sd": turn.std(),
        "speed_autocorr": (centered[1:] * centered[:-1]).sum()
        / max(1e-9, (centered**2).sum()),
    }
