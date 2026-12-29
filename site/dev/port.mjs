// Check the JavaScript ports against the Python package.
//
//     python site/dev/make_fixture.py && node site/dev/port.mjs

import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { Rng, decodeLibrary, generate } from "../humanpath.js";
import { browse, decodeScrolling, scroll } from "../scrolling.js";

const read = (path) => readFile(new URL(path, import.meta.url));

async function readData(name) {
  const file = await read(`../assets/${name}`);
  const original = await read(`../../src/humanpath/data/${name}`).catch(() => null);
  if (original) assert.ok(file.equals(original), `${name} differs from the package's`);
  return file;
}

/** Replay every case with its random numbers. `check` returns the largest difference. */
function replay(name, cases, tolerance, check) {
  let worst = 0;
  for (const [number, expected] of cases.entries()) {
    let used = 0;
    const difference = check(expected, new Rng(() => expected.uniform[used++]), number);
    assert.equal(used, expected.uniform.length, `${name} ${number}: random numbers used`);
    assert.ok(difference < tolerance, `${name} ${number}: ${difference}`);
    worst = Math.max(worst, difference);
  }
  console.log(`${name}: ${cases.length} cases agree; largest difference ${worst.toExponential(1)}`);
}

const fixture = JSON.parse(await read("fixture.json"));

const library = await decodeLibrary(await readData("movements.bin"));
replay("movements", fixture.movements, 1e-8, (expected, rng, number) => {
  const { start, end, size, options } = expected;
  const path = generate(library, start, end, size, { ...options, rng });
  assert.equal(path.xs.length, expected.count, `movement ${number}: number of points`);
  return Math.max(
    ...expected.points.flatMap(([i, x, y, time]) =>
      [path.xs[i] - x, path.ys[i] - y, path.times[i] - time].map(Math.abs),
    ),
  );
});

const recordings = await decodeScrolling(await readData("scrolling.bin"));
replay("scrolling", fixture.scrolling, 1e-9, (expected, rng, number) => {
  const move = { scroll, browse }[expected.move];
  const person = expected.person === null ? null : recordings.people[expected.person];
  const { variability } = expected;
  const result = move(recordings, expected.notches, { person, variability, rng });
  assert.deepEqual(result.map(({ step }) => step), expected.steps, `scrolling ${number}: steps`);
  return Math.max(0, ...result.map(({ time }, i) => Math.abs(time - expected.times[i])));
});
