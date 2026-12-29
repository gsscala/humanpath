"""Adapters that run each scroll generator on the same tasks.

``GENERATORS[name](dataset)`` returns a function from a task to a list of
``[seconds, amount]`` rows, one per wheel event a page would get, in notches of 100 px
and positive when the page moves down. Libraries are imported from ``work/rivals`` on
first use.

Every tool runs its own code on a virtual clock and a recording page of 1280 x 720 pixels
with its default settings, and is told how far to scroll:

* in pixels or notches, if it scrolls by a distance;
* by an element whose centre is that far from the middle of the viewport, if it only
  scrolls to elements. Several of them stop as soon as it is well in view or pick a random
  place for it, so what they scroll varies around the request;
* by the height of the page, if it only scrolls to the end.

Commands to the browser take no time, and neither do its answers. Tools marked
``"wheel": false`` in ``rivals.json`` move the page from a script, so no page sees a wheel
event from them. They get a row for every call that moves it, also for a call that the
browser animates. Events of no distance are left out.
"""

from __future__ import annotations

import asyncio
import json
import random
import subprocess
import sys
import time
import types
from collections.abc import Callable, Iterable
from pathlib import Path

from work import HERE, RIVALS

GENERATORS = {}


def generator(name: str):
    def register(load):
        GENERATORS[name] = load
        return load

    return register


# ---- recording page ----

WIDTH, HEIGHT = 1280, 720
VIEWPORT = {"width": WIDTH, "height": HEIGHT}
MIDDLE = 100_000  # Where scrolls start, far from both ends of the page.


class Page:
    """Records how it is scrolled on a virtual clock."""

    def __init__(self) -> None:
        self.now = 0.0
        self.y = MIDDLE
        self.rows: list[list] = []

    def install_clock(self) -> None:
        """Replace every way of sleeping and reading the time in this process."""
        time.sleep = self.sleep
        asyncio.sleep = self._sleep_async
        time.time = time.monotonic = time.perf_counter = lambda: self.now
        loop = types.SimpleNamespace(time=lambda: self.now)
        asyncio.get_running_loop = asyncio.get_event_loop = lambda: loop

    def sleep(self, seconds: float) -> None:
        self.now += max(0.0, float(seconds))

    async def _sleep_async(self, seconds: float, result=None):
        self.sleep(seconds)
        return result

    def scroll(self, pixels: float) -> None:
        """Move down by some pixels."""
        if pixels:
            self.rows.append([self.now, float(pixels) / 100])
            self.y += pixels

    def element(self, pixels: float) -> Callable[[], dict]:
        """The box of an element whose centre is ``pixels`` below the middle."""
        top = self.y + HEIGHT / 2 + pixels - 10
        return lambda: {"x": 600, "y": top - self.y, "width": 80, "height": 20}

    def record(self, action: Callable[[], object]) -> list[list]:
        """Run ``action`` and return how it scrolled."""
        self.now = 0.0
        self.y = MIDDLE
        self.rows = []
        action()
        return _from_first_event(self.rows)


def _from_first_event(rows: Iterable) -> list[list]:
    rows = sorted(rows, key=lambda row: row[0])
    return [[float(at - rows[0][0]), float(amount)] for at, amount in rows]


class _Mouse:
    """The mouse of a synchronous Playwright page."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def move(self, *_, **__) -> None:
        pass

    def wheel(self, _dx: float, dy: float) -> None:
        self.page.scroll(dy)


class _AsyncMouse(_Mouse):
    async def move(self, *_, **__) -> None:
        pass

    async def wheel(self, _dx: float, dy: float) -> None:
        self.page.scroll(dy)


# ---- helpers ----


def _package_without_init(name: str, folder: Path) -> None:
    """Register a package so that its modules load without running ``__init__.py``."""
    package = types.ModuleType(name)
    package.__path__ = [str(folder)]
    sys.modules[name] = package


def _fake_module(name: str, **attributes) -> None:
    module = types.ModuleType(name)
    vars(module).update(attributes)
    sys.modules[name] = module


def _run(coroutine) -> None:
    """Finish a coroutine that never really waits, since sleeping is virtual."""
    try:
        coroutine.send(None)
    except StopIteration:
        return
    raise RuntimeError("the generator waited for something other than the clock")


def _seed() -> int:
    return random.getrandbits(32)


def _pixels(task: dict) -> int:
    return 100 * task["notches"]


class _Process:
    """A program that answers every line written to it with another."""

    def __init__(self, *command: str | Path) -> None:
        self.process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        )

    def ask(self, line: str) -> str:
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()
        answer = self.process.stdout.readline()
        if not answer:
            raise RuntimeError(f"{self.process.args} stopped")
        return answer


# ---- not from elsewhere ----


@generator("humanpath")
def _humanpath(_dataset):
    from humanpath import scroll

    rng = random.Random(1)
    return lambda task: [[n.time, n.step] for n in scroll(task["notches"], rng=rng)]


@generator("constant")
def _constant(_dataset):
    # What a script without any such tool would do.
    def generate(task):
        step = 1 if task["notches"] > 0 else -1
        return [[i / 10, step] for i in range(abs(task["notches"]))]

    return generate


# ---- tools that turn the wheel by a distance ----


@generator("pydoll")
def _pydoll(_dataset):
    # autoscrape-labs/pydoll with humanize=True.
    _package_without_init("pydoll", RIVALS / "pydoll/pydoll")
    from pydoll.constants import ScrollPosition
    from pydoll.interactions.scroll import Scroll

    page = Page()
    page.install_clock()

    class Tab:
        async def _execute_command(self, command):
            page.scroll(command["params"].get("deltaY", 0))
            return {}

    def generate(task):
        up, down = ScrollPosition.UP, ScrollPosition.DOWN
        scroll = Scroll(Tab()).by(
            up if task["notches"] < 0 else down, abs(_pixels(task)), humanize=True
        )
        return page.record(lambda: _run(scroll))

    return generate


@generator("invisible-playwright")
def _invisible_playwright(_dataset):
    # oss-invisible/playwright leaves its scrolling to oss-invisible/core, the repository
    # fetched here. Its engine answers a notch with the pixels it scrolled, 100 here. The
    # Playwright package squeezes whatever takes longer into 1.5 seconds by default.
    package = RIVALS / "invisible-playwright/src/invisible_core"
    for name in ("", "._fpforge", ".juggler"):
        folder = package / name[1:]
        _package_without_init(f"invisible_core{name}", folder)
    from invisible_core.juggler._behaviour import PageActs
    from invisible_core.juggler.actions import Actions

    page = Page()
    page.install_clock()

    class Connection:
        def send(self, method, params, **_):
            if method == "Page.dispatchWheelEvent":
                page.scroll(100 * params["notchY"])
            return {"pixels": 100}

    class Session(Actions):
        def _viewport(self):
            return WIDTH, HEIGHT

    def generate(task):
        # One person per session, and a new session for every scroll.
        actions = Session(
            Connection(),
            "session",
            None,
            None,
            acts=PageActs(),
            session_seed=_seed() >> 1,
        )
        actions.position = (WIDTH / 2, HEIGHT / 2)
        return page.record(
            lambda: actions.wheel(
                0,
                _pixels(task),
                plan=actions.hand_plan(),
                budget_s=1.5,
                now=time.perf_counter,
                sleep=page.sleep,
            )
        )

    return generate


@generator("Moltskin-Browser")
def _moltskin_browser(_dataset):
    # yushui2022/Moltskin-Browser. Its scroll command sends each step and then waits.
    sys.path.insert(0, str(RIVALS / "Moltskin-Browser/moltskin/services/core"))
    from humanize import generate_wheel_steps

    page = Page()

    def play(steps):
        for _dx, dy, delay in steps:
            page.scroll(dy)
            page.sleep(delay)

    return lambda task: page.record(
        lambda: play(generate_wheel_steps(0, _pixels(task)))
    )


@generator("geefox")
def _geefox(_dataset):
    # gee-fox/geefox, on its default platform, Windows.
    folder = RIVALS / "geefox/geefox-actuator/src/geefox_actuator/browser"
    _package_without_init("geefox_browser", folder)
    from geefox_browser.humanize import human_scroll

    page = Page()
    page.install_clock()
    browser = types.SimpleNamespace(mouse=_AsyncMouse(page))
    return lambda task: page.record(
        lambda: _run(human_scroll(browser, 0, _pixels(task), rng=random))
    )


@generator("universal-web-api")
def _universal_web_api(_dataset):
    # lumingya/universal-web-api.
    page = Page()
    page.install_clock()

    class Driver:
        def run_cdp(self, _method, **event):
            page.scroll(event["deltaY"])

    for name in ("app", "app.core"):
        _fake_module(name, __path__=[])
    _fake_module("app.core.config", logger=None)
    _fake_module("app.core.driver", driver_for_tab=lambda _tab: Driver())
    _package_without_init("app.utils", RIVALS / "universal-web-api/app/utils")
    from app.utils.human_mouse import human_scroll

    return lambda task: page.record(lambda: human_scroll(None, _pixels(task)))


@generator("Chromix")
def _chromix(_dataset):
    # xiaozhou26/Chromix.
    _package_without_init("chromix", RIVALS / "Chromix/sdk/python/chromix")
    from chromix.humanize import Humanizer

    page = Page()
    page.install_clock()
    browser = types.SimpleNamespace(
        mouse=_Mouse(page), keyboard=types.SimpleNamespace(type=None, press=None)
    )
    return lambda task: page.record(
        lambda: Humanizer(browser, seed=_seed()).scroll(_pixels(task))
    )


@generator("myuri")
def _myuri(_dataset):
    # JWriter20/Myuri, whose default device is a trackpad.
    return _myuri_on(None)


@generator("myuri-mouse")
def _myuri_mouse(_dataset):
    # The same with its model of a mouse wheel, because the recorded people used one.
    return _myuri_on("mouse")


def _myuri_on(device: str | None):
    _fake_module("cursory", generate_trajectory=None)  # Only for its mouse.
    sys.path.insert(0, str(RIVALS / "myuri/python/src"))
    from myuri import make_rng, plan_wheel

    def generate(task):
        steps = plan_wheel(0, _pixels(task), make_rng(_seed()), device=device)
        return _from_first_event([at / 1000, dy / 100] for _, _, dy, at in steps if dy)

    return generate


@generator("vibatchium")
def _vibatchium(_dataset):
    # trueoriginlabs/vibatchium. It can replay the user's own swipes, but comes with none
    # and then uses a sine curve. The curve goes 27% too far, which its last event undoes.
    async def bounded(action, *_, **__):
        return await action

    _package_without_init("vibatchium", RIVALS / "vibatchium/vibatchium")
    _package_without_init("vibatchium.daemon", RIVALS / "vibatchium/vibatchium/daemon")
    _fake_module("vibatchium.daemon.settle", bounded=bounded)
    from vibatchium.humanize import humanized_scroll

    page = Page()
    page.install_clock()
    browser = types.SimpleNamespace(mouse=_AsyncMouse(page))
    return lambda task: page.record(
        lambda: _run(humanized_scroll(browser, 0, _pixels(task)))
    )


@generator("nothingtoseehere")
def _nothingtoseehere(_dataset):
    # Super-44/nothingtoseehere. It hands pyautogui up to three notches at a time, which
    # are as many wheel events at once on Linux.
    page = Page()
    page.install_clock()

    def scroll(clicks):
        for _ in range(abs(clicks)):
            page.scroll(-100 if clicks > 0 else 100)

    _fake_module(
        "pyautogui",
        scroll=scroll,
        position=lambda: (0, 0),
        size=lambda: (WIDTH, HEIGHT),
    )
    sys.path.insert(0, str(RIVALS / "nothingtoseehere"))
    from nothingtoseehere.neuromotor_input import NeuromotorMouse

    return lambda task: page.record(
        lambda: _run(NeuromotorMouse().scroll(-task["notches"]))
    )


@generator("human-behavior-playwright")
def _human_behavior_playwright(_dataset):
    # waxei/human_behavior_playwright. It takes a number of turns of 100 to 300 px, so it
    # gets the one that covers the distance on average.
    for name in ("playwright", "playwright.async_api", "playwright.sync_api"):
        _fake_module(name, __path__=[], Page=None)
    sys.path.insert(0, str(RIVALS / "human-behavior-playwright"))
    from human_behavior_playwright import HumanBehaviorControllerSync

    page = Page()
    page.install_clock()
    browser = types.SimpleNamespace(mouse=_Mouse(page))
    controller = HumanBehaviorControllerSync()

    def generate(task):
        direction = "up" if task["notches"] < 0 else "down"
        turns = max(1, round(abs(task["notches"]) / 2))
        return page.record(lambda: controller.human_scroll(browser, direction, turns))

    return generate


@generator("human-browser-use")
def _human_browser_use(_dataset):
    # andyless/human-browser-use, as its watchdog sends the events: wait, then turn.
    folder = RIVALS / "human-browser-use/human_browser_use"
    _package_without_init("human_browser_use", folder)
    _package_without_init("human_browser_use.behavior", folder / "behavior")
    from human_browser_use.behavior.scroll_dynamics import ScrollDynamics

    page = Page()

    def play(events):
        for event in events:
            page.sleep(event["delay"])
            page.scroll(event["delta_y"])

    dynamics = ScrollDynamics()
    return lambda task: page.record(
        lambda: play(dynamics.generate_scroll_events(_pixels(task)))
    )


@generator("HumanScroll")
def _humanscroll(_dataset):
    # KrAsH-CoD3/HumanScroll. It scrolls down by a distance but not up, so those tasks are
    # mirrored. A notch is one of Chrome's synthetic gestures, which returns when it has
    # scrolled, at 800 px/s. Its own investigation counts 16 wheel events in 100 px, one
    # per frame at 125 Hz. It is slower at night; here it is always two in the afternoon.
    sys.path.insert(0, str(RIVALS / "HumanScroll/src"))
    from human_scroll import HumanScroller, scroller

    class Afternoon:
        @staticmethod
        def now():
            return types.SimpleNamespace(hour=14)

    scroller.datetime = Afternoon
    page = Page()
    page.install_clock()
    speed, frame = 800, 0.008

    class Session:
        async def send(self, _method, gesture):
            left = abs(gesture["yDistance"])
            sign = 1 if gesture["yDistance"] < 0 else -1
            while left > 0:
                step = min(left, speed * frame)
                page.sleep(step / speed)
                page.scroll(sign * step)
                left -= step

    class Context:
        async def new_cdp_session(self, _page):
            return Session()

    async def evaluate(script):
        if "userAgent" in script:
            return "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        return page.y if script == "window.scrollY" else 2 * MIDDLE

    browser = types.SimpleNamespace(
        context=Context(),
        evaluate=evaluate,
        mouse=_AsyncMouse(page),
        viewport_size=VIEWPORT,
    )

    def generate(task):
        distance = abs(_pixels(task))
        rows = page.record(lambda: _run(HumanScroller(browser).scroll(distance)))
        sign = 1 if task["notches"] > 0 else -1
        return [[at, sign * amount] for at, amount in rows]

    return generate


@generator("humaninput")
def _humaninput(_dataset):
    # towa0/humaninput with the profile of its quick start.
    sys.path.insert(0, str(RIVALS / "humaninput"))
    from humaninput import profiles
    from humaninput.mouse.pointer import Pointer

    profile = profiles.load("touch_typist")

    def generate(task):
        direction = "up" if task["notches"] < 0 else "down"
        pointer = Pointer(profile, seed=_seed())
        stream = pointer.scroll(0, 0, abs(task["notches"]), direction)
        return _from_first_event([e.t_ms / 1000, e.scroll_dy] for e in stream.events)

    return generate


# ---- tools that turn the wheel until an element is in view ----


@generator("CloakBrowser")
def _cloakbrowser(_dataset):
    # CloakHQ/CloakBrowser with humanize=True, as on Windows, where it takes a notch for
    # 100 px. It puts the element in a random place of the middle 60% of the viewport.
    class Error(Exception):
        pass

    for name in ("playwright", "playwright._impl"):
        _fake_module(name, __path__=[])
    _fake_module("playwright._impl._errors", Error=Error, TimeoutError=Error)
    _fake_module("playwright._impl._js_handle", JSHandle=object)
    folder = RIVALS / "CloakBrowser/cloakbrowser"
    _package_without_init("cloakbrowser", folder)
    _package_without_init("cloakbrowser.human", folder / "human")
    from cloakbrowser.human.config import resolve_config
    from cloakbrowser.human.engine import CursorState, Human, Resolved, _Deadline

    page = Page()
    page.install_clock()

    class Worlds:
        """What the engine reads from the page."""

        def __init__(self, box):
            self.box = box

        async def viewport(self):
            return VIEWPORT

        async def frame_geometry(self, _frame):
            return 0, 0, {"x": 0, "y": 0, **VIEWPORT}

        async def call(self, _frame, function, *_):
            return {
                "doc": {"y": page.y, "maxY": 2 * MIDDLE},
                "geometry": {**self.box(), "bl": 0, "bt": 0},
                "platform": "Win32",
                "scroller": None,
            }[function]

    frame = types.SimpleNamespace(parent_frame=None)
    browser = types.SimpleNamespace(
        main_frame=frame, mouse=_AsyncMouse(page), keyboard=None
    )
    config = resolve_config("default")

    def scroll(task):
        cursor = CursorState()
        cursor.x, cursor.y, cursor.initialized = WIDTH / 2, HEIGHT / 2, True
        human = Human(browser, config, cursor)
        human.mouse = browser.mouse
        human.worlds = Worlds(page.element(_pixels(task)))
        # Playwright's default timeout.
        _run(human.scroll_into_view(Resolved(frame, 1), config, _Deadline(30_000)))

    return lambda task: page.record(lambda: scroll(task))


@generator("cloakbrowser-human")
def _cloakbrowser_human(_dataset):
    # evelaa123/cloakbrowser-human. It stops once the element is in the middle 60%.
    folder = RIVALS / "cloakbrowser-human/python/cloakbrowser_human"
    _package_without_init("cloakbrowser_human", folder)
    from cloakbrowser_human.config import resolve_config
    from cloakbrowser_human.scroll import scroll_to_element

    page = Page()
    page.install_clock()
    config = resolve_config("default")

    def scroll(task):
        box = page.element(_pixels(task))
        element = types.SimpleNamespace(bounding_box=lambda timeout: box())
        browser = types.SimpleNamespace(
            viewport_size=VIEWPORT,
            locator=lambda _: types.SimpleNamespace(first=element),
        )
        start = WIDTH / 2, HEIGHT / 2
        scroll_to_element(browser, _Mouse(page), "a", *start, config)

    return lambda task: page.record(lambda: scroll(task))


@generator("emunium")
def _emunium(_dataset):
    # DedInc/emunium scrolls until the point it is given is in the middle of the screen,
    # which is as large as the viewport here.
    _package_without_init("emunium", RIVALS / "emunium/emunium")
    from emunium import _screen
    from emunium._standalone.facade import Emunium

    page = Page()
    page.install_clock()

    class Backend:
        def size(self):
            return WIDTH, HEIGHT

        def scroll(self, clicks, _pause):
            page.scroll(-100 * clicks)

    _screen.input_backend = Backend
    emunium = object.__new__(Emunium)

    def generate(task):
        center = {"x": WIDTH // 2, "y": HEIGHT // 2 + _pixels(task)}
        return page.record(lambda: emunium.scroll_to(center))

    return generate


@generator("playwright-cursor-humanizer")
def _playwright_cursor_humanizer(_dataset):
    # orangetiger6/playwright-cursor-humanizer. Its scroll_by is a single flick of a
    # trackpad, however far, so it scrolls to an element, which takes several.
    sys.path.insert(0, str(RIVALS / "playwright-cursor-humanizer"))
    from humanmouse import HumanMouse, PathGenerator

    page = Page()
    page.install_clock()
    browser = types.SimpleNamespace(mouse=_AsyncMouse(page), viewport_size=VIEWPORT)

    def scroll(task):
        box = page.element(_pixels(task))

        class Element:
            async def bounding_box(self):
                return box()

        paths = PathGenerator(seed=_seed())
        mouse = HumanMouse(browser, paths, position=(WIDTH / 2, HEIGHT / 2))
        mouse._locator = lambda element: element
        _run(mouse.scroll_to(Element()))

    return lambda task: page.record(lambda: scroll(task))


# ---- tools that move the page from a script ----


@generator("Scroller")
def _scroller(_dataset):
    # hayj/Scroller. It goes as fast as Selenium lets it, up to 10,000 px/s, and each step
    # covers the time since the last. Here Selenium takes no time, so its steps are finer
    # than they would be in a browser. It only compares the distance with the request every
    # hundred steps, so it goes too far; in a browser, with larger steps, further still.
    names = ("selenium", "systemtools", "hjwebbrowser", "datastructuretools")
    for name in names:
        _fake_module(name, __path__=[], webdriver=None)
    for name in ("logger", "file", "location"):
        _fake_module(f"systemtools.{name}")
    _fake_module("hjwebbrowser.browser", Browser=type("Browser", (), {}))
    _fake_module("datastructuretools.setqueue")

    page = Page()
    page.install_clock()
    _fake_module(
        "systemtools.basics",
        getRandomFloat=random.random,
        getRandomInt=random.randint,
        randomSleep=lambda least, most: time.sleep(random.uniform(least, most)),
    )
    _package_without_init("scroller", RIVALS / "Scroller/scroller")
    from scroller.scroller import smartScroll

    class Driver:
        def execute_script(self, script):
            if "scrollTo" in script:
                step = script.partition("window.scrollY + ")[2].partition(")")[0]
                return page.scroll(int(step))
            if "getDocHeight" in script:
                return 2 * MIDDLE
            return HEIGHT if "innerHeight" in script else page.y

    return lambda task: page.record(
        lambda: smartScroll(
            Driver(), distance=abs(_pixels(task)), down=task["notches"] > 0
        )
    )


@generator("HumaniPy")
def _humanipy(_dataset):
    # ShreenidhiHD/HumaniPy scrolls by a share of the page, so the page is as long as the
    # task. The browser animates each of its steps.
    folder = RIVALS / "HumaniPy/humani_py"
    _package_without_init("humani_py", folder)
    _fake_module("selenium", webdriver=types.SimpleNamespace(Chrome=None))
    from humani_py.scrolling import scroll_page

    page = Page()
    page.install_clock()

    class Driver:
        def __init__(self, notches):
            self.length = 100 * abs(notches)
            self.top = page.y - (self.length if notches < 0 else 0)

        def execute_script(self, script):
            if "scrollTo" in script:
                to = script.partition("top: ")[2].partition(",")[0]
                return page.scroll(self.top + float(to) - page.y)
            if "innerHeight" in script:
                return HEIGHT
            if "scrollHeight" in script:
                return HEIGHT + self.length
            return page.y - self.top

    def generate(task):
        direction = "up" if task["notches"] < 0 else "down"
        return page.record(lambda: scroll_page(Driver(task["notches"]), direction))

    return generate


@generator("HumanCursor")
def _humancursor(_dataset):
    # riflosnake/HumanCursor asks the browser to bring an element into view smoothly.
    class WebElement:
        pass

    selenium = "selenium.webdriver"
    for name in ("selenium", selenium, f"{selenium}.common", f"{selenium}.remote"):
        _fake_module(name, __path__=[], Firefox=type("Firefox", (), {}))
    _fake_module(f"{selenium}.common.action_chains", ActionChains=lambda *_, **__: None)
    _fake_module(f"{selenium}.remote.webelement", WebElement=WebElement)
    folder = RIVALS / "HumanCursor/humancursor"
    _package_without_init("humancursor", folder)
    _fake_module("humancursor.utilities", __path__=[])
    _fake_module("humancursor.utilities.web_adjuster", WebAdjuster=lambda _: None)

    page = Page()
    page.install_clock()  # Before it imports sleep by name.
    from humancursor.web_cursor import WebCursor

    def scroll(task):
        class Driver:
            def execute_script(self, script, _element):
                if "scrollIntoView" in script:
                    page.scroll(_pixels(task))
                return False

        WebCursor(Driver()).scroll_into_view_of_element(WebElement())

    return lambda task: page.record(lambda: scroll(task))


# ---- JavaScript tools, see generators_js.mjs ----


def _javascript(name: str):
    def load(_dataset):
        node = _Process("node", HERE / "generators_js.mjs", name)
        return lambda task: _from_first_event(
            json.loads(node.ask(json.dumps({**task, "seed": _seed()})))
        )

    generator(name)(load)


for _name in (
    "ghost-cursor",
    "webcmd",
    "hero",
    "openchrome",
    "phantomwright",
    "Imposter",
    "humanjs",
    "definitely-not-a-robot",
    "ghost-scroll",
    "nativewright",
    "shy-mouse",
    "wayfern-humanize",
    "human-control.js",
    "human-behavior-simulation-kit",
    "human-cursor",
):
    _javascript(_name)
