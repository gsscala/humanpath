// Check the JavaScript port against the Python package.
//
//     python site/dev/make_fixture.py && node site/dev/port.mjs

import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { Rng, decodeLibrary, generate } from "../humanpath.js";

const read = (path) => readFile(new URL(path, import.meta.url));
const file = await read("../assets/movements.bin");
const original = await read("../../src/humanpath/data/movements.bin").catch(() => null);
if (original) assert.ok(file.equals(original), "movements.bin differs from the package's");

const library = await decodeLibrary(file);
const cases = JSON.parse(await read("fixture.json"));
let worst = 0;
for (const [number, expected] of cases.entries()) {
  let used = 0;
  const rng = new Rng(() => expected.uniform[used++]);
  const path = generate(library, expected.start, expected.end, expected.size, {
    ...expected.options,
    rng,
  });
  assert.equal(path.xs.length, expected.count, `case ${number}: number of points`);
  assert.equal(used, expected.uniform.length, `case ${number}: random numbers used`);
  for (const [i, x, y, time] of expected.points) {
    for (const difference of [path.xs[i] - x, path.ys[i] - y, path.times[i] - time]) {
      assert.ok(Math.abs(difference) < 1e-8, `case ${number}, point ${i}: ${difference}`);
      worst = Math.max(worst, Math.abs(difference));
    }
  }
}
console.log(`${cases.length} cases agree; largest difference ${worst.toExponential(1)}`);
