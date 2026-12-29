// JavaScript port of humanpath.scrolling (library.py and wheel.py), used by the demo on
// this page. dev/port.mjs checks it against the Python original.

import { Rng, unpack } from "./humanpath.js";

const PAUSE = 0.5;
const CLOSE = 0.12;
const OPPOSITE = 1;
const BLUR = 0.25 / 60;
const SHORTEST = 0.004;
const FARTHEST = 40;
const PACE_SPREAD = 0.06;

const sum = (values) => values.reduce((total, value) => total + value, 0);

/** Scrolls by distance and direction, in the order in which these first came up. */
function sortScrolls(scrolls) {
  const shelf = new Map();
  for (const scroll of scrolls) {
    const { distance, down } = scroll;
    const key = `${distance} ${down}`;
    if (!shelf.has(key)) shelf.set(key, { distance, down, scrolls: [] });
    shelf.get(key).scrolls.push(scroll);
  }
  return [...shelf.values()];
}

/** Everything one person scrolled, as runs of { gap, step }. */
class Person {
  constructor(runs) {
    this.runs = runs;
    this.scrolls = runs.flatMap(splitRun);
    this.shelf = sortScrolls(this.scrolls);
    this.pauses = runs.flatMap((run) =>
      run.slice(1).filter(({ gap }) => gap > PAUSE).map(({ gap }) => gap),
    );
    this.shortPauses = this.pauses
      .toSorted((a, b) => a - b)
      .slice(0, Math.floor(this.pauses.length / 2) + 1);
    this.longScrolls = this.scrolls
      .toSorted((a, b) => a.distance - b.distance)
      .slice(-(Math.floor(this.scrolls.length / 10) + 1));
    this.habits = runs.map(habit).filter(Boolean);
  }
}

function splitAtPauses(run) {
  const pieces = [];
  run.forEach((notch, index) => {
    if (!index || notch.gap > PAUSE) pieces.push([]);
    pieces.at(-1).push(notch);
  });
  return pieces;
}

function splitRun(run) {
  const found = [];
  for (const piece of splitAtPauses(run)) {
    const total = sum(piece.map(({ step }) => step));
    if (!total) continue;
    found.push({
      steps: piece.map(({ step }) => step * Math.sign(total)),
      gaps: piece.slice(1).map(({ gap }) => gap),
      down: total > 0,
      distance: Math.abs(total),
    });
  }
  return found;
}

function habit(run) {
  const moves = splitAtPauses(run)
    .map((piece) => ({ pause: piece[0].gap, distance: sum(piece.map(({ step }) => step)) }))
    .filter(({ distance }) => distance);
  const total = sum(moves.map(({ distance }) => distance));
  if (!total) return null;
  return moves.map(({ pause, distance }) => ({ pause, distance: distance * Math.sign(total) }));
}

/** Decode scrolling.bin: one line of JSON, then zlib-compressed uint16 values. */
export async function decodeScrolling(buffer) {
  const { header, view } = await unpack(buffer);
  let position = 0;
  const people = header.notches.map((count) => {
    const runs = [];
    for (let i = 0; i < count; i++, position += 2) {
      const value = view.getUint16(position, true);
      if (value < 2) runs.push([]);
      runs.at(-1).push({ gap: (value >> 1) / 1000, step: value & 1 ? 1 : -1 });
    }
    return new Person(runs);
  });
  return { people, shelf: sortScrolls(people.flatMap(({ scrolls }) => scrolls)) };
}

/** Pick a recording, preferring about the same distance and the same direction. */
function choose(shelf, distance, down, rng) {
  const misfits = shelf.map(
    (group) =>
      Math.abs(Math.log(group.distance / distance)) / CLOSE + (group.down === down ? 0 : OPPOSITE),
  );
  const best = Math.min(...misfits);
  const weights = shelf.map(
    ({ scrolls }, i) => scrolls.length * Math.exp(-0.5 * (misfits[i] ** 2 - best ** 2)),
  );
  return rng.choice(rng.weightedChoice(shelf, weights).scrolls);
}

/** Add or remove notches in the middle, keeping how a scroll starts and ends. */
function resize(recorded, distance, rng) {
  const steps = [...recorded.steps];
  const gaps = [...recorded.gaps];
  for (let missing; (missing = distance - sum(steps)) !== 0; ) {
    const forward = [...steps.keys()].filter((i) => steps[i] > 0);
    let inner = forward.filter((i) => i >= 1 && i < steps.length - 1);
    if (!inner.length) inner = forward;
    if (missing < 0) {
      const index = rng.choice(inner);
      steps.splice(index, 1);
      if (gaps.length) gaps.splice(Math.min(index, gaps.length - 1), 1);
    } else if (inner.length >= 4 && missing > 2) {
      const length = Math.min(missing, steps.length - 2);
      const start = rng.integer(1, steps.length - 1 - length);
      const piece = steps.slice(start, start + length);
      const gained = sum(piece);
      if (gained > 0 && gained <= missing) {
        steps.splice(start + length, 0, ...piece);
        gaps.splice(start + length, 0, ...gaps.slice(start, start + length));
      } else {
        steps.splice(start, 0, 1);
        gaps.splice(start, 0, gaps[start]);
      }
    } else {
      const index = rng.choice(inner);
      steps.splice(index, 0, 1);
      gaps.splice(index, 0, gaps.length ? rng.choice(gaps) : 0.05);
    }
  }
  return { steps, gaps };
}

/** Add one scroll without pauses, starting `pause` seconds after the last notch. */
function append(result, library, notches, pause, { person, variability, rng }) {
  const shelf = person ? person.shelf : library.shelf;
  const distance = Math.abs(notches);
  const { steps, gaps } = resize(choose(shelf, distance, notches > 0, rng), distance, rng);
  const pace = Math.exp(rng.gauss() * (PACE_SPREAD * variability));
  const way = notches > 0 ? 1 : -1;
  let time = (result.at(-1)?.time ?? 0) + pause;
  result.push({ time, step: steps[0] * way });
  for (let i = 0; i < Math.min(gaps.length, steps.length - 1); i++) {
    const blur = variability * rng.uniform(-BLUR, BLUR);
    time += Math.max(SHORTEST, gaps[i] * pace + blur);
    result.push({ time, step: steps[i + 1] * way });
  }
}

/** Scroll to a place known in advance. Returns a list of { time, step }. */
export function scroll(library, notches, options = {}) {
  const { variability = 1, rng = new Rng() } = options;
  let { person = null } = options;
  const result = [];
  const way = notches > 0 ? 1 : -1;
  let left = Math.abs(notches);
  while (left) {
    let part = left;
    if (left > FARTHEST) {
      person ??= rng.choice(library.people);
      part = rng.choice(person.longScrolls).distance;
    }
    const pause = result.length && person ? rng.choice(person.shortPauses) : 0;
    append(result, library, part * way, pause, { person, variability, rng });
    left -= part;
  }
  return result;
}

/** Read through a page: scroll, pause to look, and sometimes go back a little. */
export function browse(library, notches, options = {}) {
  const { variability = 1, rng = new Rng() } = options;
  const person = options.person ?? rng.choice(library.people);
  const result = [];
  const goal = Math.abs(notches);
  const way = notches > 0 ? 1 : -1;
  let position = 0;
  while (position < goal) {
    for (const [index, move] of rng.choice(person.habits).entries()) {
      const distance = Math.min(move.distance, goal - position);
      if (position + distance < 0) continue;
      let pause = index ? move.pause : rng.choice(person.pauses);
      pause *= Math.exp(rng.gauss() * (PACE_SPREAD * variability));
      append(result, library, distance * way, result.length ? pause : 0, { person, variability, rng });
      position += distance;
      if (position === goal) break;
    }
  }
  return result;
}
