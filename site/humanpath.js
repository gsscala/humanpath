// JavaScript port of the humanpath Python package (library.py, geometry.py,
// movement.py and trajectory.py), used by the demo on this page.
// dev/port.mjs checks it against the Python original.

const DIFFICULTY_WIDTH = 0.15;
const TEMPO_WIDTH = 0.4;
const DIRECTION_FOCUS = 4;

const DURATION_NOISE = 0.07;
const TIMING_NOISE = 0.02;
const CURVATURE_NOISE = 0.15;
const LANDING_NOISE = 0.2;
const MAX_LANDING_ERROR = 0.95;

export const REPORT_RATE = 125;

const clamp = (value, low, high) => Math.max(low, Math.min(high, value));

/** Same algorithms as in Python's random module, on top of any uniform source. */
export class Rng {
  constructor(uniform = Math.random) {
    this.random = uniform;
    this.spare = null;
  }
  gauss() {
    let z = this.spare;
    this.spare = null;
    if (z === null) {
      const angle = this.random() * 2 * Math.PI;
      const radius = Math.sqrt(-2 * Math.log(1 - this.random()));
      z = Math.cos(angle) * radius;
      this.spare = Math.sin(angle) * radius;
    }
    return z;
  }
  uniform(low, high) {
    return low + (high - low) * this.random();
  }
  /** Python's _randbelow, as it works when only random() is given. */
  below(count) {
    const most = 2 ** 53;
    const limit = (most - (most % count)) / most;
    let drawn = this.random();
    while (drawn >= limit) drawn = this.random();
    return Math.floor(drawn * most) % count;
  }
  integer(low, high) {
    return low + this.below(high - low + 1);
  }
  choice(items) {
    return items[this.below(items.length)];
  }
  weightedChoice(items, weights) {
    let total = 0;
    const cumulative = weights.map((weight) => (total += weight));
    const drawn = this.random() * total;
    const picked = firstIndex(cumulative, (c) => c > drawn);
    return items[Math.min(picked, items.length - 1)];
  }
}

/** Read a data file of the package: one line of JSON, then zlib-compressed numbers. */
export async function unpack(buffer) {
  const bytes = new Uint8Array(buffer);
  const newline = bytes.indexOf(10);
  const header = JSON.parse(new TextDecoder().decode(bytes.subarray(0, newline)));
  const stream = new Blob([bytes.subarray(newline + 1)])
    .stream()
    .pipeThrough(new DecompressionStream("deflate"));
  return { header, view: new DataView(await new Response(stream).arrayBuffer()) };
}

/** Decode movements.bin, which holds int16 values. */
export async function decodeLibrary(buffer) {
  const { header, view } = await unpack(buffer);
  const values = new Int16Array(view.byteLength / 2);
  for (let i = 0; i < values.length; i++) values[i] = view.getInt16(2 * i, true);

  const { count } = header;
  const [difficulty, tempo, angle, alongError, lateralError, duration] = Array.from(
    { length: 6 },
    (_, row) =>
      Float64Array.from(
        values.subarray(row * count, (row + 1) * count),
        (value) => value / header.trait_scale,
      ),
  );
  const steps = values.subarray(6 * count);
  return { ...header, difficulty, tempo, angle, alongError, lateralError, duration, steps };
}

function firstIndex(sorted, test) {
  let low = 0;
  let high = sorted.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (test(sorted[middle])) high = middle;
    else low = middle + 1;
  }
  return low;
}

function positions(library, first) {
  const result = [0];
  let sum = 0;
  for (let i = first; i < first + library.bins; i++) {
    sum += library.steps[i];
    result.push(sum / library.position_scale);
  }
  return result;
}

export function recordingAt(library, index) {
  const offset = 2 * library.bins * index;
  return {
    index,
    alongError: library.alongError[index],
    lateralError: library.lateralError[index],
    duration: library.duration[index],
    along: positions(library, offset),
    lateral: positions(library, offset + library.bins),
  };
}

/** Pick a recorded movement, favoring similar conditions. */
function match(library, difficulty, tempo, angle, rng) {
  const reach = 3 * DIFFICULTY_WIDTH;
  const first = firstIndex(library.difficulty, (d) => d >= difficulty - reach);
  const last = firstIndex(library.difficulty, (d) => d > difficulty + reach);
  const logs = [];
  for (let i = first; i < last; i++) {
    const a = (library.difficulty[i] - difficulty) / DIFFICULTY_WIDTH;
    const b = (library.tempo[i] - tempo) / TEMPO_WIDTH;
    logs.push(DIRECTION_FOCUS * Math.cos(library.angle[i] - angle) - 0.5 * (a * a + b * b));
  }
  const peak = logs.reduce((a, b) => Math.max(a, b), -Infinity);
  let total = 0;
  const cumulative = logs.map((value) => (total += Math.exp(value - peak)));
  const drawn = rng.random() * total;
  const picked = firstIndex(cumulative, (c) => c > drawn);
  return recordingAt(library, first + Math.min(picked, cumulative.length - 1));
}

const typicalDuration = (library, difficulty) =>
  library.fitts[0] + library.fitts[1] * difficulty;

function interpolate(values, position) {
  const index = Math.min(Math.trunc(position), values.length - 2);
  const fraction = position - index;
  return values[index] * (1 - fraction) + values[index + 1] * fraction;
}

const targetOffset = (target, x, y) =>
  Math.hypot(
    (2 * (x - target.center[0])) / target.size[0],
    (2 * (y - target.center[1])) / target.size[1],
  );

function shiftEffort(xs, ys, warp) {
  warp = clamp(warp, -0.3, 0.3);
  const bins = xs.length - 1;
  const at = xs.map((_, step) => {
    const progress = step / bins;
    return clamp(bins * (progress + warp * Math.sin(Math.PI * progress)), 0, bins);
  });
  return [at.map((p) => interpolate(xs, p)), at.map((p) => interpolate(ys, p))];
}

function sampleMovement(library, start, target, { tempo, variability, rng }) {
  const tx = target.center[0] - start[0];
  const ty = target.center[1] - start[1];
  const distance = Math.hypot(tx, ty);
  if (distance < 1e-9) return { duration: 0, xs: [0, 0], ys: [0, 0] };
  const ux = tx / distance;
  const uy = ty / distance;

  const widthAlong = 1 / Math.hypot(ux / target.size[0], uy / target.size[1]);
  const difficulty = Math.log2(1 + distance / widthAlong);
  const hardest = library.difficulty[library.difficulty.length - 1];
  const known = clamp(difficulty, library.difficulty[0], hardest);
  const recording = match(library, known, tempo, Math.atan2(ty, tx), rng);
  const noise = (scale) => clamp(rng.gauss(), -2.5, 2.5) * scale * variability;

  let along = recording.alongError + noise(LANDING_NOISE);
  let lateral = recording.lateralError + noise(LANDING_NOISE);
  const miss = Math.hypot(along, lateral);
  if (miss > MAX_LANDING_ERROR) {
    along *= MAX_LANDING_ERROR / miss;
    lateral *= MAX_LANDING_ERROR / miss;
  }
  const ex = tx + ((along * ux - lateral * uy) * target.size[0]) / 2;
  const ey = ty + ((along * uy + lateral * ux) * target.size[1]) / 2;

  let duration = recording.duration * Math.exp(noise(DURATION_NOISE));
  duration *= typicalDuration(library, difficulty) / typicalDuration(library, known);

  const precision = Math.min(1, (2 ** known - 1) / Math.max(1e-9, 2 ** difficulty - 1));
  const curvature = Math.exp(noise(CURVATURE_NOISE));
  let xs = [];
  let ys = [];
  recording.along.forEach((position, i) => {
    const remaining = position - 1;
    const aside = recording.lateral[i] * curvature;
    const shrink = precision + (1 - precision) * Math.min(1, Math.hypot(remaining, aside));
    const a = 1 + remaining * shrink;
    const b = aside * shrink;
    xs.push(a * ex - b * ey);
    ys.push(a * ey + b * ex);
  });

  [xs, ys] = shiftEffort(xs, ys, noise(TIMING_NOISE));
  xs[xs.length - 1] = ex;
  ys[ys.length - 1] = ey;
  return { duration, xs, ys, recording };
}

function settlingTime(movement, start, target) {
  const last = movement.xs.length - 1;
  let settled = last;
  while (settled >= 0) {
    const x = start[0] + movement.xs[settled];
    const y = start[1] + movement.ys[settled];
    if (targetOffset(target, x, y) > 0.9) break;
    settled--;
  }
  return (movement.duration * Math.min(settled + 1, last)) / last;
}

function render(start, end, schedule) {
  const total = Math.max(...schedule.map((item) => item.begin + item.movement.duration));
  const times = Array.from({ length: Math.ceil(total * REPORT_RATE) }, (_, i) => i / REPORT_RATE);
  times.push(total);
  const xs = times.map(() => start[0]);
  const ys = times.map(() => start[1]);
  for (const { begin, movement } of schedule) {
    const last = movement.xs.length - 1;
    times.forEach((time, i) => {
      if (time <= begin) return;
      const position = last * Math.min(1, (time - begin) / movement.duration);
      xs[i] += interpolate(movement.xs, position);
      ys[i] += interpolate(movement.ys, position);
    });
  }
  [xs[xs.length - 1], ys[ys.length - 1]] = end;
  return { xs, ys, times };
}

/**
 * Generate a trajectory from `start` to one target center, or through a list of them.
 * `size` is a diameter or [width, height]. Returns parallel arrays xs, ys and times.
 */
export function generate(library, start, end, size, options = {}) {
  const { tempo = 0, speed = 1, variability = 1, durationLimits = [0.01, 5] } = options;
  const rng = options.rng ?? new Rng();
  const sizes = typeof size === "number" ? [size, size] : size;
  const centers = typeof end[0] === "number" ? [end] : end;
  const schedule = [];
  let position = start;
  let begin = 0;
  let earlierEnd = 0;
  for (const center of centers) {
    const target = { center, size: sizes };
    const sampled = sampleMovement(library, position, target, { tempo, variability, rng });
    const duration = clamp(sampled.duration, ...durationLimits) / speed;
    const movement = { ...sampled, duration };
    schedule.push({ begin, movement });

    const ready = Math.max(begin + settlingTime(movement, position, target), earlierEnd);
    earlierEnd = Math.max(earlierEnd, begin + duration);
    begin = Math.ceil(ready * REPORT_RATE) / REPORT_RATE;
    position = [position[0] + movement.xs.at(-1), position[1] + movement.ys.at(-1)];
  }
  return { ...render(start, position, schedule), schedule };
}
