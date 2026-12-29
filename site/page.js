import { REPORT_RATE, decodeLibrary, generate } from "./humanpath.js";

const $ = (selector) => document.querySelector(selector);
const root = document.documentElement;
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

// Paths are { xs, ys, times } everywhere, as in the Python package.

function sampleAt({ xs, ys, times }, time) {
  let i = 1;
  while (i < times.length - 1 && times[i] < time) i++;
  const span = times[i] - times[i - 1];
  const f = span > 0 ? Math.min(1, Math.max(0, (time - times[i - 1]) / span)) : 1;
  return [xs[i - 1] + (xs[i] - xs[i - 1]) * f, ys[i - 1] + (ys[i] - ys[i - 1]) * f];
}

/** One point every 8 ms, so that dots mean the same for every path. */
function resample(path) {
  const total = path.times.at(-1);
  const times = Array.from({ length: Math.ceil(total * REPORT_RATE) }, (_, i) => i / REPORT_RATE);
  times.push(total);
  const points = times.map((time) => sampleAt(path, time));
  return { xs: points.map((p) => p[0]), ys: points.map((p) => p[1]), times };
}

/** Speeds of a resampled path, smoothed because browsers report in uneven steps. */
function speedsOf({ xs, ys }) {
  const steps = xs.map((x, i) => (i ? Math.hypot(x - xs[i - 1], ys[i] - ys[i - 1]) : 0));
  const kernel = [-5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5].map((k) => [k, Math.exp(-(k * k) / 8)]);
  const sum = kernel.reduce((total, [, weight]) => total + weight, 0);
  const smooth = steps.map((_, i) =>
    kernel.reduce((total, [k, weight]) => total + weight * (steps[i + k] ?? 0), 0) / sum,
  );
  smooth[0] = smooth[smooth.length - 1] = 0;
  return smooth.map((step) => step * REPORT_RATE);
}

/** The colors of the current theme, for the canvases. */
function readPalette() {
  const style = getComputedStyle(root);
  const read = (name) => style.getPropertyValue(name).trim();
  return { ink: read("--ink"), pink: read("--pink"), halo: read("--halo") };
}

function setUpDemo() {
  const hero = $("#demo");
  const field = $(".hero-canvas");
  const chart = $(".speed-canvas");
  const circles = [...document.querySelectorAll(".target")];
  const result = $(".result");
  const again = $(".again");
  $(".targets").hidden = false;
  $(".readout").hidden = false;

  let palette = readPalette();
  let library = null;
  let ready = null; // What to do once the recordings are here.
  let shown = []; // { path, speeds, color, faint, begin }, begin in seconds.
  let clockStart = 0;
  let frame = 0;
  let trail = []; // Recent pointer positions: { x, y, time }, in ms.
  let rest = null; // Where the last movement ended.
  let last = null; // The last request, for "Draw 20 more".
  let touched = false;

  const locate = (event) => {
    const box = hero.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top, time: event.timeStamp };
  };
  const centerOf = (circle) => {
    const box = circle.getBoundingClientRect();
    const origin = hero.getBoundingClientRect();
    return {
      center: [box.left + box.width / 2 - origin.left, box.top + box.height / 2 - origin.top],
      size: box.width,
    };
  };

  function fit(canvas) {
    const scale = Math.min(2, devicePixelRatio || 1);
    const { clientWidth: width, clientHeight: height } = canvas;
    if (canvas.width !== Math.round(width * scale) || canvas.height !== Math.round(height * scale)) {
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
    }
    const context = canvas.getContext("2d");
    context.setTransform(scale, 0, 0, scale, 0, 0);
    context.clearRect(0, 0, width, height);
    context.lineJoin = context.lineCap = "round";
    return { context, width, height };
  }

  function drawPointer(context, x, y) {
    context.save();
    context.translate(x, y);
    context.beginPath();
    for (const [px, py] of [[0, 0], [0, 17], [4, 13.5], [6.8, 19.5], [9.6, 18.2], [6.9, 12.4], [12, 12]])
      context.lineTo(px, py);
    context.closePath();
    context.lineWidth = 2.5;
    context.strokeStyle = palette.halo;
    context.fillStyle = palette.pink;
    context.stroke();
    context.fill();
    context.restore();
  }

  function drawField(now) {
    const { context } = fit(field);
    for (const { path, color, faint, begin } of shown) {
      const elapsed = now - begin;
      if (elapsed <= 0) continue;
      const count = path.times.findLastIndex((time) => time <= elapsed) + 1;
      context.strokeStyle = context.fillStyle = palette[color];
      context.globalAlpha = faint ? 0.55 : 1;
      context.lineWidth = 1.2;
      context.beginPath();
      for (let i = 0; i < count; i++) context.lineTo(path.xs[i], path.ys[i]);
      context.stroke();
      if (faint) continue;
      context.beginPath();
      for (let i = 0; i < count; i++) {
        context.moveTo(path.xs[i] + 2.3, path.ys[i]);
        context.arc(path.xs[i], path.ys[i], 2.3, 0, 7);
      }
      context.fill();
    }
    context.globalAlpha = 1;

    // What the visitor is doing right now.
    const recent = performance.now() - 600;
    context.fillStyle = palette.ink;
    for (const { x, y, time } of trail) {
      if (time < recent) continue;
      context.globalAlpha = (0.5 * (time - recent)) / 600;
      context.beginPath();
      context.arc(x, y, 2.3, 0, 7);
      context.fill();
    }
    context.globalAlpha = 1;

    const moving = shown.findLast(({ color, faint, begin }) => color === "pink" && !faint && now >= begin);
    if (moving) drawPointer(context, ...sampleAt(moving.path, now - moving.begin));
  }

  function drawChart(now) {
    const { context, width, height } = fit(chart);
    const bottom = height - 22;
    const end = Math.max(1, ...shown.map(({ begin, path }) => begin + path.times.at(-1)));
    const top = Math.max(1, ...shown.flatMap(({ speeds }) => speeds));
    const sx = (width - 2) / end;
    const sy = (bottom - 4) / top;

    context.fillStyle = context.strokeStyle = palette.ink;
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(0, bottom + 0.5);
    context.lineTo(width, bottom + 0.5);
    context.font = '13px "Recursive Sans", sans-serif';
    const every = end * 70 > width ? 2 : end > 2.5 ? 1 : 0.5;
    for (let tick = 0; tick <= end; tick += every) {
      context.moveTo(tick * sx + 0.5, bottom);
      context.lineTo(tick * sx + 0.5, bottom + 5);
      const label = `${tick} s`;
      const room = context.measureText(label).width;
      context.fillText(label, Math.min(width - room, Math.max(0, tick * sx - room / 2)), height - 3);
    }
    context.stroke();

    for (const { path, speeds, color, faint, begin } of shown) {
      const count = path.times.findLastIndex((time) => time <= now - begin) + 1;
      if (count < 2) continue;
      context.beginPath();
      for (let i = 0; i < count; i++) context.lineTo((begin + path.times[i]) * sx, bottom - speeds[i] * sy);
      context.strokeStyle = context.fillStyle = palette[color];
      context.globalAlpha = faint ? 0.4 : 1;
      context.lineWidth = faint ? 1 : 2;
      context.stroke();
      if (faint) continue;
      context.lineTo((begin + path.times[count - 1]) * sx, bottom);
      context.lineTo(begin * sx, bottom);
      context.globalAlpha = 0.14;
      context.fill();
    }
    context.globalAlpha = 1;
  }

  function draw() {
    frame = 0;
    const now = reducedMotion.matches ? Infinity : (performance.now() - clockStart) / 1000;
    drawField(now);
    drawChart(now);
    const running = shown.some(({ begin, path }) => now < begin + path.times.at(-1));
    const fading = trail.length && trail.at(-1).time > performance.now() - 600;
    if (running || (fading && !reducedMotion.matches)) request();
  }
  function request() {
    frame ||= requestAnimationFrame(draw);
  }
  root.addEventListener("themechange", () => {
    palette = readPalette();
    request();
  });
  function show(items, startNow = true) {
    shown = items.map((item) => ({ begin: 0, ...item, speeds: speedsOf(item.path) }));
    if (startNow) clockStart = performance.now();
    request();
  }

  /** The opening: one visit to every circle. */
  function tour() {
    let position = centerOf(circles[3]).center;
    let begin = 0;
    const items = [];
    for (const number of [2, 0, 1, 4]) {
      const { center, size } = centerOf(circles[number]);
      const path = generate(library, position, center, size);
      items.push({ path, color: "pink", begin });
      last = { start: position, target: { center, size }, items: [{ path, color: "pink" }] };
      begin += path.times.at(-1) + 0.12;
      position = [path.xs.at(-1), path.ys.at(-1)];
    }
    rest = position;
    again.disabled = false;
    show(items);
  }

  /**
   * The visitor's movement to a circle: from their last click or longer pause outside of
   * it, until they stopped moving.
   */
  function ownMovement(target, pressedAt) {
    const samples = trail.filter(({ time }) => time <= pressedAt);
    const outside = ({ x, y }) => Math.hypot(x - target.center[0], y - target.center[1]) > target.size / 2;
    let first = 0;
    for (let i = samples.length - 1; i > 0; i--) {
      if (samples[i].time - samples[i - 1].time > 300 && outside(samples[i - 1])) {
        first = i - 1;
        break;
      }
    }
    const used = samples.slice(first);
    if (used.length < 5 || !outside(used[0])) return null;
    // The pause itself is not part of the movement.
    const origin = Math.max(used[0].time, used[1].time - 16);
    return {
      xs: used.map((s) => s.x),
      ys: used.map((s) => s.y),
      times: used.map((s) => Math.max(0, s.time - origin) / 1000),
    };
  }

  function visit(circle, event) {
    const target = centerOf(circle);
    const byMouse = event.detail > 0 && !touched;
    const own = byMouse ? ownMovement(target, event.timeStamp) : null;
    trail = byMouse ? trail.slice(-1) : [];
    let start = own ? [own.xs[0], own.ys[0]] : rest;
    if (!start || Math.hypot(start[0] - target.center[0], start[1] - target.center[1]) < target.size / 2) {
      if (byMouse || start) {
        result.textContent = "You are already there. Go for another circle.";
        return;
      }
      start = [target.center[0] / 2, target.center[1]];
    }

    const run = () => {
      const path = generate(library, start, target.center, target.size);
      const items = [{ path, color: "pink" }];
      const seconds = (p) => `${p.times.at(-1).toFixed(2)} s`;
      if (own) items.unshift({ path: resample(own), color: "ink" });
      result.textContent = own
        ? `You took ${seconds(own)}, humanpath ${seconds(path)}.`
        : `humanpath took ${seconds(path)}.`;
      last = { start, target, items };
      again.disabled = false;
      rest = own ? [own.xs.at(-1), own.ys.at(-1)] : [path.xs.at(-1), path.ys.at(-1)];
      show(items);
    };
    if (library) run();
    else {
      ready = run;
      result.textContent = "Loading the recordings.";
    }
  }

  again.addEventListener("click", () => {
    const { start, target, items } = last;
    const extra = Array.from({ length: 20 }, () => ({
      path: generate(library, start, target.center, target.size),
      color: "pink",
      faint: true,
    }));
    const times = extra.map(({ path }) => path.times.at(-1));
    result.textContent = `The 20 new ones took ${Math.min(...times).toFixed(2)} to ${Math.max(...times).toFixed(2)} s.`;
    show([...extra, ...items]);
  });

  for (const circle of circles) circle.addEventListener("click", (event) => visit(circle, event));

  addEventListener("pointerdown", (event) => (touched = event.pointerType === "touch"), true);
  addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch") return;
    const events = event.getCoalescedEvents?.() ?? [];
    for (const each of events.length ? events : [event]) trail.push(locate(each));
    const oldest = event.timeStamp - 6000;
    while (trail[0].time < oldest) trail.shift();
    if (event.target instanceof Node && hero.contains(event.target)) request();
  });

  let width = hero.clientWidth;
  new ResizeObserver(() => {
    if (hero.clientWidth !== width && library) {
      width = hero.clientWidth;
      trail = [];
      tour();
      clockStart = -Infinity;
    }
    request();
  }).observe(hero);
  document.fonts.ready.then(request);

  fetch("assets/movements.bin")
    .then((response) => {
      if (!response.ok) throw new Error(response.statusText);
      return response.arrayBuffer();
    })
    .then(decodeLibrary)
    .then((decoded) => {
      library = decoded;
      if (ready) ready();
      else tour();
    })
    .catch(() => {
      result.textContent = "The recordings did not load, so the demo cannot run. Reload the page to try again.";
      for (const circle of circles) circle.disabled = true;
    });
}

function setUpComparison() {
  const table = $(".comparison table");
  const rows = [...table.querySelectorAll("[data-path]")];
  const LENGTH = 190; // Of the movement, in drawing units.
  const RADIUS = 20; // Of the assumed targets, in pixels.
  const SECONDS = 2.5;
  let number = 0;
  let data = null;

  // The narrow layout turns rows into grids, which would hide them from screen readers.
  table.classList.add("with-drawings");
  const roles = { thead: "rowgroup", tbody: "rowgroup", tr: "row", td: "cell" };
  table.role = "table";
  for (const [tag, role] of Object.entries(roles))
    for (const element of table.querySelectorAll(tag)) element.role = role;
  for (const element of table.querySelectorAll("th"))
    element.role = element.scope === "col" ? "columnheader" : "rowheader";

  for (const row of rows) {
    const heading = row.querySelector("th");
    const wrapper = document.createElement("span");
    wrapper.className = "generator";
    const label = document.createElement("span");
    label.append(...heading.childNodes);
    wrapper.append(label);
    wrapper.insertAdjacentHTML(
      "beforeend",
      '<svg viewBox="0 0 240 72" preserveAspectRatio="xMinYMid" aria-hidden="true"></svg><svg viewBox="0 0 240 56" preserveAspectRatio="none" aria-hidden="true"></svg>',
    );
    heading.append(wrapper);
  }

  /** A path turned to run from left to right: { along, aside } in pixels, and times. */
  function load(name) {
    const [x0, y0, x1, y1] = data.tasks[number];
    const distance = Math.hypot(x1 - x0, y1 - y0);
    const [ux, uy] = [(x1 - x0) / distance, (y1 - y0) / distance];
    const flat = data.paths[name][number];
    const raw = { xs: [], ys: [], times: [] };
    for (let i = 0; i < flat.length; i += 3) {
      const [dx, dy] = [flat[i + 1] - x0, flat[i + 2] - y0];
      raw.times.push(flat[i] / 1000);
      raw.xs.push(dx * ux + dy * uy);
      raw.ys.push(dy * ux - dx * uy);
    }
    return resample(raw);
  }

  /** How far a path and its target reach to either side. */
  const extent = ({ ys }) => [Math.min(-RADIUS, ...ys), Math.max(RADIUS, ...ys)];

  function drawRow(row, path, distance, scale) {
    const color = row.classList.contains("ours") ? "var(--pink)" : "var(--ink)";
    const left = 4;
    const [top, bottom] = extent(path);
    const middle = 36 - (scale * (top + bottom)) / 2;
    const line = path.xs.map(
      (x, i) => `${(left + x * scale).toFixed(1)} ${(middle + path.ys[i] * scale).toFixed(1)}`,
    );
    const speeds = speedsOf(path);
    const peak = Math.max(...speeds);
    const curve = speeds.map(
      (speed, i) => `${((path.times[i] / SECONDS) * 240).toFixed(1)} ${(52 - (46 * speed) / peak).toFixed(1)}`,
    );
    const [drawing, chart] = row.querySelectorAll("svg");
    drawing.innerHTML =
      `<circle cx="${left + distance * scale}" cy="${middle}" r="${RADIUS * scale}" style="fill:var(--disc)"/>` +
      `<g fill="none" style="stroke:${color}" stroke-linecap="round" stroke-linejoin="round">` +
      `<path d="M${line.join("L")}" stroke-width="1"/>` +
      `<path d="${line.map((point) => `M${point}h0`).join("")}" stroke-width="3"/></g>`;
    chart.innerHTML =
      `<path d="M${curve.join("L")}L${curve.at(-1).split(" ")[0]} 52L0 52Z" style="fill:${color}" opacity=".14"/>` +
      `<path d="M${curve.join("L")}" fill="none" style="stroke:${color}" stroke-width="1.6" vector-effect="non-scaling-stroke"/>` +
      `<path d="M0 52H240" style="stroke:var(--ink)" stroke-width="1" opacity=".35" vector-effect="non-scaling-stroke"/>`;
  }

  function draw() {
    const [x0, y0, x1, y1] = data.tasks[number];
    const distance = Math.hypot(x1 - x0, y1 - y0);
    const paths = rows.map((row) => load(row.dataset.path));
    // One scale for all rows, as large as the widest path allows.
    const height = Math.max(...paths.map(extent).map(([top, bottom]) => bottom - top));
    const width = Math.max(distance + RADIUS, ...paths.flatMap(({ xs }) => xs));
    const scale = Math.min(68 / height, 232 / width, LENGTH / distance);
    rows.forEach((row, i) => drawRow(row, paths[i], distance, scale));
    $(".which").textContent = `This is movement ${number + 1} of ${data.tasks.length}.`;
  }
  const step = (by) => () => {
    number = (number + by + data.tasks.length) % data.tasks.length;
    draw();
  };
  $(".previous").addEventListener("click", step(-1));
  $(".next").addEventListener("click", step(1));

  const observer = new IntersectionObserver(
    async ([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      const response = await fetch("assets/benchmark.json").catch(() => null);
      if (!response?.ok) {
        for (const drawing of table.querySelectorAll("svg, .drawn")) drawing.remove();
        return;
      }
      data = await response.json();
      for (const part of [$(".picker"), $(".extra"), $(".drawn-note")]) part.hidden = false;
      draw();
    },
    { rootMargin: "1200px" },
  );
  observer.observe(table);
}

function setUpCopy() {
  const button = $(".copy");
  if (!navigator.clipboard) return;
  button.hidden = false;
  button.addEventListener("click", async () => {
    await navigator.clipboard.writeText("pip install humanpath");
    button.textContent = "Copied";
    setTimeout(() => (button.textContent = "Copy"), 2000);
  });
}

setUpCopy();
setUpComparison();
setUpDemo();
