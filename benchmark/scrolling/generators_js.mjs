// Run a JavaScript scroll generator on a virtual clock. Started by generators.py:
//   node generators_js.mjs ghost-cursor
// Every input line is a task with a seed, and is answered with the wheel events of the
// page, or the calls that scroll it: [[seconds, notches of 100 px], ...]
import { createRequire, Module } from 'node:module'
import { createInterface } from 'node:readline'

const bundles = createRequire(new URL('work/rivals/npm/', import.meta.url))

// The browser drivers are not installed; everything they would do is below.
class ElementHandle {}
const load = Module._load
Module._load = function (request, ...rest) {
    if (/^(ghost-cursor|phantomwright-driver|playwright|puppeteer)|puppeteer-humanize/.test(request))
        return { ElementHandle }
    return load.call(this, request, ...rest)
}

// Several tools log what they do, and standard output carries the answers.
for (const method of ['debug', 'error', 'info', 'log', 'warn']) console[method] = () => {}

// ---- virtual clock ----

let now = 0
let timers = []
let lastTimer = 0
const realImmediate = setImmediate

function addTimer(delay, callback, every) {
    const timer = { id: ++lastTimer, at: now + delay, callback, every }
    timer.ref = timer.unref = () => timer
    timers.push(timer)
    return timer
}
const milliseconds = (delay) => Math.max(0, Number(delay) || 0)
globalThis.setTimeout = (callback, delay, ...args) =>
    addTimer(milliseconds(delay), () => callback(...args))
globalThis.setInterval = (callback, delay, ...args) =>
    addTimer(milliseconds(delay), () => callback(...args), Math.max(1, milliseconds(delay)))
// nativewright spins on setImmediate up to its deadline, so a turn has to take some time.
globalThis.setImmediate = (callback, ...args) => addTimer(0.05, () => callback(...args))
globalThis.clearTimeout = globalThis.clearInterval = globalThis.clearImmediate = (timer) => {
    timers = timers.filter((other) => other !== timer)
}
globalThis.performance.now = () => now
globalThis.Date = class extends Date {
    constructor(...args) {
        super(...(args.length ? args : [now]))
    }
    static now() {
        return now
    }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// Some tools return before they have scrolled, so go on until nothing has moved for this
// long after a tool is done. ghost-scroll also never stops one of its timers.
const QUIET_MS = 2000

/** Run `action` and its timers, in the order in which they are due. */
async function play(action) {
    now = 0
    timers = []
    let end = Infinity
    let failure
    action().then(
        () => (end = now),
        (error) => ((failure = error), (end = now)),
    )
    for (;;) {
        await new Promise((resolve) => realImmediate(resolve))
        if (failure) throw failure
        const lastMove = events.length ? events.at(-1)[0] * 1000 : 0
        const next = timers.reduce(
            (first, timer) =>
                timer.at < first.at || (timer.at === first.at && timer.id < first.id)
                    ? timer
                    : first,
            { at: Infinity },
        )
        if (next.at === Infinity && end === Infinity)
            throw new Error('the generator waited for something other than the clock')
        if (next.at === Infinity || next.at > Math.max(end, lastMove) + QUIET_MS) return
        now = Math.max(now, next.at)
        if (next.every) next.at += next.every
        else timers.splice(timers.indexOf(next), 1)
        next.callback()
    }
}

function seedMathRandom(seed) {
    let state = seed >>> 0
    Math.random = () => {
        // mulberry32
        state = (state + 0x6d2b79f5) | 0
        let t = Math.imul(state ^ (state >>> 15), 1 | state)
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296
    }
}

// ---- a page of 1280 x 720 in a Puppeteer or Playwright browser ----

const WIDTH = 1280
const HEIGHT = 720
const MIDDLE = 100_000
const LONGEST = 2 * MIDDLE

let events = []
let scrollY = MIDDLE
let mirror = 1 // -1 for a tool that only scrolls down, when the task is to go up

/** Scroll by some pixels. Events that would not move the page are not recorded. */
function move(pixels) {
    if (!pixels) return
    pixels *= mirror
    events.push([now / 1000, pixels / 100])
    scrollY += pixels
}

const wheel = async (x, y) => move(typeof x === 'object' ? x.deltaY : y)

const send = async (method, params) => {
    if (method === 'Input.dispatchMouseEvent' && params.type === 'mouseWheel')
        move(params.deltaY)
    return {}
}

/** An element whose centre is `pixels` below the middle of the viewport. */
function elementAt(pixels) {
    const top = scrollY + HEIGHT / 2 + pixels - 10
    const box = () => ({ x: 600, y: top - scrollY, width: 80, height: 20 })
    return Object.assign(new ElementHandle(), {
        boundingBox: async () => box(),
        getBoundingClientRect: box,
        evaluate: async (read, ...args) => read(element, ...args),
    })
}

globalThis.window = {
    innerWidth: WIDTH,
    innerHeight: HEIGHT,
    devicePixelRatio: 1,
    scrollX: 0,
    get scrollY() {
        return scrollY
    },
    scrollBy: (x, y) => move(y),
}
const sizes = {
    scrollWidth: WIDTH, offsetWidth: WIDTH, clientWidth: WIDTH,
    scrollHeight: LONGEST, offsetHeight: LONGEST, clientHeight: LONGEST,
}
globalThis.document = { documentElement: sizes, body: sizes }

const page = {
    mouse: { wheel, move: async () => {} },
    viewportSize: () => ({ width: WIDTH, height: HEIGHT }),
    evaluate: async (read, ...args) => read(...args),
    _client: { send },
}

// ---- tools ----

// Each entry loads a tool and returns its way to scroll by some pixels, down if positive.
const TOOLS = {
    // Its default scrollSpeed of 100 sends the whole distance as one event.
    'ghost-cursor'() {
        const { GhostCursor } = bundles('./ghost-cursor.cjs')
        return (pixels) => new GhostCursor(page).scroll({ y: pixels })
    },

    // It only scrolls to elements, to a random place in the middle 60% of the viewport.
    webcmd() {
        const { DEFAULT_CONFIG, humanScrollIntoView } = bundles('./webcmd.cjs')
        const mouse = { move: async () => {}, wheel }
        return (pixels) => {
            const element = elementAt(pixels)
            const { boundingBox } = element
            return humanScrollIntoView(page, mouse, boundingBox, 640, 360, DEFAULT_CONFIG)
        }
    },

    // Its emulator plans positions. Hero's Interactor turns the wheel by the difference and
    // waits until the page has stood still for three frames. "doesBrowserAnimateScrolling"
    // is what it says of every Chrome after version 90.
    hero() {
        const { default: Emulator } = bundles('./hero.cjs')
        const run = async (step) => {
            if (step.command !== 'scroll') return
            move(step.mousePosition[1] - scrollY)
            await sleep(3 * (1000 / 60))
        }
        return (pixels) => {
            const helper = {
                scrollOffset: Promise.resolve({ x: 0, y: scrollY }),
                mousePosition: { x: 640, y: 360 },
                viewportSize: { width: WIDTH, height: HEIGHT },
                doesBrowserAnimateScrolling: true,
            }
            const step = { command: 'scroll', mousePosition: [0, scrollY + pixels] }
            return new Emulator().playInteractions([[step]], run, helper)
        }
    },

    openchrome() {
        const { humanScroll } = bundles('./openchrome.cjs')
        return (pixels) => humanScroll(page, pixels)
    },

    phantomwright() {
        const { scrollHuman } = bundles('./phantomwright.cjs')
        return (pixels) => scrollHuman(page, pixels)
    },

    // It repeats one recording of ghost-scroll after another until 80% of an element shows,
    // so the last one overshoots. It takes any element above the viewport to be in it and
    // never scrolls up; those tasks are mirrored.
    Imposter() {
        const { default: Imposter } = bundles('./Imposter.cjs')
        return async (pixels) => {
            mirror = Math.sign(pixels)
            const target = { evaluate: async (read, ...args) => read(...args) }
            // In view once its bottom is within 1.2 viewports.
            const top = 1.2 * HEIGHT - 20 + Math.abs(pixels)
            const y = () => top - Math.abs(scrollY - MIDDLE)
            const element = Object.assign(new ElementHandle(), {
                getBoundingClientRect: () => ({ x: 600, y: y(), width: 80, height: 20 }),
            })
            await Object.create(Imposter.prototype).scrollTo(element, target)
        }
    },

    // As its Playwright package does, with the default personality: wait, then turn the
    // wheel by whole pixels and carry the rest over.
    humanjs() {
        const { createRng, planScroll, resolvePersonality } = bundles('./humanjs.cjs')
        const { scroll } = resolvePersonality('careful')
        return async (pixels, seed) => {
            const [from, to] = [scrollY, scrollY + pixels]
            const options = { bounds: { min: 0, max: LONGEST } }
            let planned = from
            for (const step of planScroll(from, to, scroll, createRng(seed), options)) {
                await sleep(step.delayBeforeMs)
                planned += step.delta
                move(Math.round(planned) - scrollY)
            }
        }
    },

    'definitely-not-a-robot'() {
        const { createHuman } = bundles('./definitely-not-a-robot.cjs')
        const driver = {
            name: 'recorder',
            wheel,
            moveMouse: async () => {},
            viewport: async () => ({ width: WIDTH, height: HEIGHT }),
            scrollOffset: async () => ({ x: 0, y: scrollY, maxX: 0, maxY: LONGEST }),
            locate: () => null,
        }
        return (pixels, seed) => createHuman({}, { driver, seed }).scroll({ by: pixels })
    },

    // It takes notches of the wheel. For a single one it plays a recording of any length;
    // the tasks are longer.
    'ghost-scroll'() {
        const { humanScroll } = bundles('./ghost-scroll.cjs')
        return async (pixels) => {
            const scroller = await humanScroll(page)
            await scroller.scroll(Math.abs(pixels) / 100, pixels > 0 ? 'down' : 'up')
        }
    },

    nativewright() {
        const { humanScroll } = bundles('./nativewright.cjs')
        const state = () => ({ x: 0, y: scrollY, maxX: 0, maxY: LONGEST })
        // What its page functions return for the scrolling document.
        const container = {
            evaluate: async ({ name }) => (name === 'pageScrollState' ? state() : {}),
            asElement: () => null,
            dispose: async () => {},
        }
        const frame = { evaluateHandle: async () => container }
        return (pixels) => humanScroll({ ...page, mainFrame: () => frame }, pixels)
    },

    // It only scrolls to elements. It takes their place in the viewport for the place in the
    // document, which is the same at the top; to go up, it starts lower and the element's
    // place is given as it reads it.
    'shy-mouse'() {
        const ShyMouse = bundles('./shy-mouse.cjs')
        return (pixels) => {
            const start = Math.max(0, -pixels)
            const top = HEIGHT / 2 - 10 + start + pixels
            scrollY = start
            const element = {
                boundingBox: async () => ({ x: 600, y: top, width: 80, height: 20 }),
                evaluateHandle: async () => {
                    throw new Error('the window scrolls, not a container')
                },
            }
            return new ShyMouse(page).scrollToElement(element)
        }
    },

    'wayfern-humanize'() {
        const { humanScroll } = bundles('./wayfern-humanize.cjs')
        return (pixels) => humanScroll(page, 0, pixels)
    },

    // A new persona for every scroll, as for every session.
    'human-control.js'() {
        const { createPersona, humanWheel, setPersona } = bundles('./human-control.js.cjs')
        return (pixels, seed) => {
            setPersona(createPersona(seed))
            return humanWheel(send, pixels)
        }
    },

    'human-behavior-simulation-kit'() {
        const { humanScroll } = bundles('./human-behavior-simulation-kit.cjs')
        return (pixels) => {
            const direction = pixels > 0 ? 'down' : 'up'
            return humanScroll(page, { direction, distance: Math.abs(pixels) })
        }
    },

    'human-cursor'() {
        const { createCursor } = bundles('./human-cursor.cjs')
        return (pixels) => createCursor(page).scroll({ y: pixels })
    },
}

// ---- main ----

const scroll = TOOLS[process.argv[2]]()
for await (const line of createInterface({ input: process.stdin })) {
    const { notches, seed } = JSON.parse(line)
    seedMathRandom(seed)
    events = []
    scrollY = MIDDLE
    mirror = 1
    await play(async () => scroll(100 * notches, seed))
    process.stdout.write(JSON.stringify(events) + '\n')
}
