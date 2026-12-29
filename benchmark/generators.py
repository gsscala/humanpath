"""Adapters that run each generator with its default settings.

An adapter is a function that prepares a generator and returns a callable mapping one
task to a path. Register new ones with ``@generator(name)``. Libraries are imported from
``work/rivals/<repository>``, see ``rivals.json``.
"""

from __future__ import annotations

import math
import os
import random
import sys
import types
from collections.abc import Callable
from pathlib import Path

import numpy as np
from virtual_desktop import VirtualDesktop
from work import HERE, RIVALS

Generate = Callable[[dict], np.ndarray]
GENERATORS: dict[str, Callable[[], Generate]] = {}


def generator(name: str):
    def register(prepare: Callable[[], Generate]):
        GENERATORS[name] = prepare
        return prepare

    return register


def _pixels(point) -> tuple[int, int]:
    return round(point[0]), round(point[1])


def _package_without_init(name: str, folder: Path) -> None:
    """Make submodules importable without running a package's own imports."""
    package = types.ModuleType(name)
    package.__path__ = [str(folder)]
    sys.modules[name] = package


@generator("humanpath")
def humanpath() -> Generate:
    sys.path.insert(0, str(HERE.parent / "src"))
    from humanpath import generate

    rng = random.Random(1)
    tempo: dict[int, float] = {}

    def run(task):
        # One simulated person per real one, but without knowing their real tempo.
        person = tempo.setdefault(task["user"], rng.gauss(0.0, 1.0))
        path = generate(
            task["start"], task["target"], task["width"], tempo=person, rng=rng
        )
        return np.column_stack([path.times, path.xs, path.ys])

    return run


@generator("human-input-0.1.0")
def human_input() -> Generate:
    sys.path.insert(0, str(RIVALS / "human-input/src"))
    from human_input.trajectory import _rng, generate_trajectory

    _rng.seed(1)

    def run(task):
        xs, ys, times = generate_trajectory(
            task["start"], task["target"], task["width"]
        )
        return np.column_stack([times, xs, ys])

    return run


@generator("cursory")
def cursory(frequency: int = 60) -> Generate:
    sys.path.insert(0, str(RIVALS / "cursory"))
    from cursory import generate_trajectory

    seeds = random.Random(1)

    def run(task):
        points, times = generate_trajectory(
            tuple(task["start"]),
            tuple(task["end"]),
            frequency=frequency,
            seed=seeds.getrandbits(32),
        )
        return np.column_stack([np.array(times) / 1000.0, points])

    return run


@generator("cursory-125hz")
def cursory_fast() -> Generate:
    return cursory(125)


@generator("pyclick")
def pyclick() -> Generate:
    desktop = VirtualDesktop()
    desktop.install()
    sys.path.insert(0, str(RIVALS / "pyclick"))
    from pyclick import HumanClicker

    clicker = HumanClicker()
    return lambda task: desktop.record(
        task["start"], lambda: clicker.move(_pixels(task["end"]))
    )


@generator("windmouse")
def windmouse() -> Generate:
    desktop = VirtualDesktop()
    desktop.install()
    _package_without_init("windmouse", RIVALS / "windmouse/src")
    from windmouse.pyautogui_controller import PyautoguiMouseController

    def run(task):
        start, end = _pixels(task["start"]), _pixels(task["end"])
        controller = PyautoguiMouseController(*start, *end)
        # Values from its README.
        return desktop.record(
            start,
            lambda: controller.move_to_target(tick_delay=0.005, step_duration=0.1),
        )

    return run


@generator("humancursor")
def humancursor() -> Generate:
    desktop = VirtualDesktop()
    desktop.install()
    webdriver = types.ModuleType("selenium.webdriver")
    for browser in ("Chrome", "Edge", "Firefox", "Safari"):
        setattr(webdriver, browser, type(browser, (), {}))
    sys.modules["selenium"] = types.ModuleType("selenium")
    sys.modules["selenium.webdriver"] = webdriver
    _package_without_init("humancursor", RIVALS / "HumanCursor/humancursor")
    from humancursor.system_cursor import SystemCursor

    cursor = SystemCursor()
    return lambda task: desktop.record(
        task["start"], lambda: cursor.move_to(_pixels(task["end"]))
    )


@generator("humanmovemouse")
def humanmovemouse() -> Generate:
    desktop = VirtualDesktop()
    desktop.install()
    # Imported for its recorder, which is not used here.
    pynput = types.ModuleType("pynput")
    pynput.mouse = pynput.keyboard = types.SimpleNamespace()
    sys.modules.setdefault("pynput", pynput)
    sys.path.insert(0, str(RIVALS / "HumanMoveMouse/src"))
    from humanmouse.controllers.mouse_controller import HumanMouseController

    controller = HumanMouseController()

    def run(task):
        start, end = _pixels(task["start"]), _pixels(task["end"])
        return desktop.record(start, lambda: controller.move(start, end))

    return run


@generator("nothingtoseehere")
def nothingtoseehere() -> Generate:
    desktop = VirtualDesktop()
    desktop.install()
    sys.path.insert(0, str(RIVALS / "nothingtoseehere"))
    from nothingtoseehere.neuromotor_input import NeuromotorMouse

    mouse = NeuromotorMouse()

    def run(task):
        def move():
            # Virtual sleeps never suspend, so one step completes the coroutine.
            coroutine = mouse.move_to(*_pixels(task["end"]), target_width=task["width"])
            try:
                coroutine.send(None)
            except StopIteration:
                return
            raise RuntimeError("the movement was suspended")

        return desktop.record(task["start"], move)

    return run


@generator("bumblebee")
def bumblebee() -> Generate:
    desktop = VirtualDesktop()
    desktop.install()
    _package_without_init("bumblebee", RIVALS / "bumblebee/src/bumblebee")
    from bumblebee.mouse import Mouse

    mouse = Mouse(sleep=desktop.sleep)
    return lambda task: desktop.record(
        task["start"], lambda: mouse.move(*_pixels(task["end"]))
    )


@generator("mousecrack")
def mousecrack() -> Generate:
    """Port of ``inference/index.ts``, which needs a native desktop module."""
    import onnxruntime

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1
    session = onnxruntime.InferenceSession(
        str(RIVALS / "mousecrack/inference/public/model.onnx"), options
    )
    source, sink = session.get_inputs()[0].name, session.get_outputs()[0].name
    components, outputs = 5, 3

    def sample(parameters):
        noise = -np.log(-np.log(np.random.random(components)))
        chosen = int(np.argmax(parameters[:components] + noise))
        first = components + chosen * 2 * outputs
        mean = parameters[first : first + outputs]
        spread = np.logaddexp(0, parameters[first + outputs : first + 2 * outputs])
        dx, dy, dt = mean + spread * np.random.normal(size=outputs)
        return dx, dy, dt if dt > 0 else 2.0

    def run(task):
        (x, y), (end_x, end_y) = task["start"], task["end"]
        step, elapsed = (0.0, 0.0, 0.0), 0.0
        path, history = [(0.0, round(x), round(y))], []
        for _ in range(500):
            if math.hypot(end_x - x, end_y - y) < 3.0:
                break
            history.append([*step, end_x - x, end_y - y])
            result = session.run([sink], {source: np.array([history], np.float32)})[0]
            step = sample(result.ravel()[-components * (1 + 2 * outputs) :])
            x, y, elapsed = x + step[0], y + step[1], elapsed + step[2]
            path.append((elapsed, round(x), round(y)))
        path.append((elapsed + (step[2] or 2.0), round(end_x), round(end_y)))
        path = np.array(path, float)
        smooth = path.copy()
        if len(path) >= 7:
            for i in range(1, len(path) - 1):
                smooth[i, 1:] = path[max(0, i - 3) : i + 4, 1:].mean(axis=0)
        smooth[:, 0] /= 1000.0
        return smooth

    return run


@generator("abcurves")
def abcurves() -> Generate:
    """Its continuous planner, started from rest and stopped once on the target."""
    sys.path.insert(0, str(RIVALS / "ABCurves"))
    import abcurves

    counts_per_pixel = 2.7  # A guess: 1920 pixels spanning about 100 degrees of view.
    settled = 100  # Milliseconds.
    seeds = random.Random(1)

    def run(task):
        start, end = np.array(task["start"]), np.array(task["end"])
        flip = np.array([1.0, -1.0])
        goal = (end - start) * flip
        planner = abcurves.load(
            seed=seeds.getrandbits(31), initial_xy=(0.0, 0.0), prewarm=False
        )
        planner.update_target(tuple(goal * counts_per_pixel), timestamp_us=0)
        result = planner.advance(3_000_000)
        moved = result["xy"] / counts_per_pixel
        inside = np.hypot(*(moved - goal).T) < task["width"] / 2
        arrived = np.convolve(inside, np.ones(settled), "valid") == settled
        stop = int(np.argmax(arrived)) + settled if arrived.any() else len(moved)
        return np.column_stack(
            [result["time_us"][:stop] / 1e6, start + moved[:stop] * flip]
        )

    return run


@generator("mime")
def mime() -> Generate:
    os.environ.setdefault("TRAIN_DIR", str(RIVALS / "MIME-mouse/training"))
    sys.path.insert(0, str(RIVALS / "MIME-mouse"))
    from generate import generate

    seeds = random.Random(1)

    def run(task):
        path = generate(*task["start"], *task["end"], seed=seeds.getrandbits(31))
        return path[:, [2, 0, 1]]

    return run
