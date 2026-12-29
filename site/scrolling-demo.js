// The scrolling part of the page. Everywhere here, a scroll is a list of { time, step }: the
// seconds since the first notch, and how far that notch moves the page (down is positive).

import { fit, followPalette } from "./canvas.js";
import { browse, decodeScrolling, scroll } from "./scrolling.js";

const $ = (selector) => document.querySelector(selector);
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

const NOTCH = 100; // Pixels.
const STOPPED = 600; // Milliseconds without a notch after which a scroll is over.
const PAUSE = 0.5; // The same in seconds, for humanpath's own.
const PEOPLE_SECONDS = 2.2; // Width of the drawings in the panes.

const durationOf = (notches) => notches.at(-1)?.time ?? 0;
const distanceOf = (notches) => notches.reduce((total, { step }) => total + step, 0);
const inSeconds = (time) => `${time.toFixed(time < 10 ? 2 : 0)} s`;
const inNotches = (count) => `${count} ${count === 1 ? "notch" : "notches"}`;

/** Each notch as a stroke from where the page was to where it went. */
function strokesOf(notches) {
  let position = 0;
  return notches.map(({ time, step }) => ({ time, from: position, to: (position += step) }));
}

function rangeOf(strokes) {
  const places = strokes.map(({ to }) => to);
  return [Math.min(0, ...places), Math.max(0, ...places)];
}

/** The same drawing as an SVG, for the panes and the table. */
function drawStrokes(notches, { color, width, height, seconds, reach }) {
  const strokes = strokesOf(notches);
  const [low, high] = rangeOf(strokes);
  const unit = (height - 4) / Math.max(reach, high - low);
  const x = (time) => (2 + (time / seconds) * (width - 4)).toFixed(1);
  const y = (place) => (2 + (place - low) * unit).toFixed(1);
  const marks = strokes.map(({ time, from, to }) => `M${x(time)} ${y(from)}V${y(to)}`);
  const treads = strokes.slice(1).map(({ time, from }, i) => `M${x(strokes[i].time)} ${y(from)}H${x(time)}`);
  return (
    `<svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true">` +
    `<g fill="none" style="stroke:${color}">` +
    `<path d="${treads.join("")}" opacity=".45" vector-effect="non-scaling-stroke"/>` +
    `<path d="${marks.join("")}" stroke-width="2.5" vector-effect="non-scaling-stroke"/></g></svg>`
  );
}

function setUpDemo() {
  const demo = $(".wheel-demo");
  const [own, ours] = demo.querySelectorAll(".pane");
  const chart = $(".descent canvas");
  const result = $(".wheel-result");
  const scrollButton = $(".scroll-12");
  const readButton = $(".read-page");
  demo.hidden = false;

  let library = null;
  let shown = []; // { strokes, seconds, color, label, faint, preview, begin }, begin in ms.
  let frame = 0;
  let latest = 0; // Time of the last frame.
  let run = null; // What humanpath is doing: { notches, strokes, begin, start, pixels, done }.
  let recording = null; // What the visitor is doing: { notches, begin, start, waiting }.
  let earlier = []; // Humanpath's previous answers to the same request.
  const palette = followPalette(request);

  // ---- drawing ----

  const show = (notches, color, options = {}) => ({
    strokes: strokesOf(notches),
    seconds: durationOf(notches),
    color,
    begin: -Infinity,
    ...options,
  });

  function drawSeries(context, { strokes, color }, count, x, y, faint) {
    // You end at the exact moment and humanpath begins there, so neither hides the other.
    const aside = color === "pink" ? 1.25 : -1.25;
    context.strokeStyle = palette[color];
    context.lineCap = "butt";
    context.globalAlpha = faint ? 0.28 : 0.5;
    context.lineWidth = 1;
    context.beginPath();
    for (let i = 1; i < count; i++) {
      context.moveTo(x(strokes[i - 1].time), y(strokes[i].from));
      context.lineTo(x(strokes[i].time), y(strokes[i].from));
    }
    context.stroke();
    context.globalAlpha = faint ? 0.4 : 1;
    context.lineWidth = faint ? 1.5 : 2.5;
    context.beginPath();
    for (const { time, from, to } of strokes.slice(0, count)) {
      context.moveTo(x(time) + aside, y(from));
      context.lineTo(x(time) + aside, y(to));
    }
    context.stroke();
    context.globalAlpha = 1;
  }

  function drawTimes(context, width, height, x, seconds) {
    const every = [0.5, 1, 2, 5, 10, 20, 30, 60].find((step) => x(step) - x(0) > 48) ?? 120;
    context.strokeStyle = context.fillStyle = palette.ink;
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(0, height - 21.5);
    context.lineTo(width, height - 21.5);
    for (let tick = 0; tick <= seconds; tick += every) {
      context.moveTo(x(tick), height - 21);
      context.lineTo(x(tick), height - 16);
      write(context, `${tick} s`, x(tick), 0.5, height - 3, width);
    }
    context.stroke();
  }

  /** `share` is how much of the text goes to the left of x. */
  function write(context, text, x, share, y, width) {
    const room = context.measureText(text).width;
    context.fillText(text, Math.min(width - room, Math.max(0, x - room * share)), y);
  }

  function drawChart(now) {
    const { context, width, height } = fit(chart);
    // The first to finish gets the top row, so that no line crosses the label of another.
    const labelled = shown.filter(({ label }) => label).sort((a, b) => a.seconds - b.seconds);
    const floor = height - 34 - 20 * 3;
    const elapsed = ({ begin }) => (now - begin) / 1000;
    const live = recording ? elapsed(recording) : 0;
    const seconds = Math.max(1.5, live, ...shown.map((series) => series.seconds)) * 1.03;
    const [low, high] = rangeOf(shown.flatMap(({ strokes }) => strokes));
    const unit = Math.min(32, (floor - 6) / Math.max(1, high - low));
    const x = (time) => 4 + (time / seconds) * (width - 8);
    const y = (place) => 6 + (place - low) * unit;

    context.font = '14px "Recursive Sans", sans-serif';
    drawTimes(context, width, height, x, seconds);
    for (const series of shown) {
      const time = elapsed(series);
      const count = series.strokes.filter((stroke) => stroke.time <= time).length;
      if (series.preview) drawSeries(context, series, series.strokes.length, x, y, true);
      drawSeries(context, series, count, x, y, series.faint);
      const row = labelled.indexOf(series);
      if (row < 0 || time < series.seconds) continue;
      const end = x(series.seconds);
      const baseline = floor + 20 * (row + 1);
      context.fillStyle = context.strokeStyle = palette[series.color];
      context.globalAlpha = 0.45;
      context.lineWidth = 1;
      context.beginPath();
      context.moveTo(end, y(series.strokes.at(-1).to));
      context.lineTo(end, baseline - 14);
      context.stroke();
      context.globalAlpha = 1;
      write(context, series.label, end + 3, 1, baseline, width);
    }
  }

  /** Follow the wheel the way browsers do, gliding to each new position. */
  function movePane(now) {
    const passed = run.strokes.filter(({ time }) => time <= (now - run.begin) / 1000);
    const goal = run.start + (passed.at(-1)?.to ?? 0) * run.pixels;
    const rest = goal - run.position;
    const finished = passed.length === run.strokes.length && Math.abs(rest) < 0.5;
    run.position = finished ? goal : run.position + rest * (1 - Math.exp((latest - now) / 45));
    ours.scrollTop = run.position;
    if (finished) finish();
  }

  function draw() {
    frame = 0;
    const now = performance.now();
    if (run) movePane(now);
    latest = now;
    drawChart(now);
    const drawing = shown.some(({ begin, seconds }) => now < begin + seconds * 1000);
    if (run || recording || drawing) request();
  }
  function request() {
    frame ||= requestAnimationFrame(draw);
  }

  // ---- humanpath ----

  function finish() {
    const { report } = run;
    run = null;
    readButton.textContent = "Read the page";
    result.textContent = report;
  }

  /** What a script would do that waits equally long after every notch. */
  function steady(distance) {
    const step = Math.sign(distance);
    return Array.from({ length: Math.abs(distance) }, (_, i) => ({ time: i / 10, step }));
  }

  /** Humanpath's scroll with the constant delay behind it. */
  const pair = (notches, beside, options) => [
    show(steady(distanceOf(notches)), "ink", { ...options, label: "a notch every 100 ms", faint: true, preview: false }),
    ...beside,
    show(notches, "pink", { ...options, label: `humanpath, ${inSeconds(durationOf(notches))}` }),
  ];

  /** Let humanpath scroll its pane, next to what the visitor did if there is anything. */
  function play(notches, { start = 0, pixels = NOTCH, beside = [], preview = false, report }) {
    const begin = reducedMotion.matches ? -Infinity : performance.now();
    const distance = distanceOf(notches);
    shown = pair(notches, beside, { begin, preview });
    run = { strokes: strokesOf(notches), begin, start, pixels, position: start, report };
    latest = performance.now();
    if (reducedMotion.matches) {
      ours.scrollTop = start + distance * pixels;
      finish();
    } else ours.scrollTop = start;
    request();
  }

  function stop() {
    if (!run) return;
    const count = run.strokes.filter(({ time }) => time <= (performance.now() - run.begin) / 1000).length;
    const series = shown.at(-1);
    Object.assign(series, { strokes: series.strokes.slice(0, count), preview: false, label: "" });
    run.report = `Stopped after ${inNotches(count)}.`;
    finish();
    request();
  }

  scrollButton.addEventListener("click", () => {
    stop();
    drop();
    const notches = scroll(library, 12);
    const beside = earlier.map((one) => show(one, "pink", { faint: true }));
    play(notches, { beside, report: `humanpath scrolled 12 notches in ${inSeconds(durationOf(notches))}.` });
    earlier = [...earlier, notches].slice(-10);
  });

  readButton.addEventListener("click", () => {
    if (run?.reading) return stop();
    stop();
    drop();
    earlier = [];
    const notches = browse(library, Math.round((ours.scrollHeight - ours.clientHeight) / NOTCH));
    const length = inSeconds(durationOf(notches));
    const pauses = notches.filter(({ time }, i) => i && time - notches[i - 1].time > PAUSE).length;
    const back = notches.filter(({ step }) => step < 0).length;
    const report =
      `humanpath read the page in ${length}. It paused ${pauses} ${pauses === 1 ? "time" : "times"} ` +
      (back ? `and went back by ${inNotches(back)} in total.` : "and never went back.");
    play(notches, { preview: true, report });
    if (!run) return;
    run.reading = true;
    readButton.textContent = "Stop reading";
    result.textContent = `humanpath is reading. This takes ${length}.`;
  });

  // ---- the visitor ----

  /** Forget a scroll the visitor has not finished. */
  function drop() {
    clearTimeout(recording?.waiting);
    recording = null;
  }

  /**
   * How many notches an event stands for. A wheel with notches reports multiples of 120 in
   * wheelDeltaY and moves the page by 50 pixels or more for each. A trackpad moves it by 40
   * for the same number, or by less at a time. Its steps are added up.
   */
  function readWheel(event) {
    const turned = Math.abs(event.wheelDeltaY ?? 0);
    const pixels = event.deltaMode === 0 ? event.deltaY : event.deltaY * (event.deltaMode === 1 ? 33 : 400);
    const turns = turned / 120;
    if (turns && Number.isInteger(turns) && Math.abs(pixels) > 45 * turns)
      return Math.sign(event.deltaY) * turns;
    recording.smooth = true;
    recording.left += pixels;
    const whole = Math.trunc(recording.left / NOTCH);
    recording.left -= whole * NOTCH;
    return whole;
  }

  function finishOwn() {
    const { notches, start, smooth } = recording;
    recording = null;
    const distance = distanceOf(notches);
    if (!distance) {
      result.textContent = notches.length
        ? "You are back where you started. Scroll somewhere else and humanpath follows."
        : "That was less than a notch. Scroll a little further.";
      return;
    }
    const answer = scroll(library, distance);
    const [yours, its] = [notches, answer].map((one) => inSeconds(durationOf(one)));
    play(answer, {
      start,
      pixels: (own.scrollTop - start) / distance,
      beside: [show(notches, "ink", { label: `you, ${yours}` })],
      report:
        `You scrolled ${inNotches(Math.abs(distance))} ${distance > 0 ? "down" : "up"} in ${yours}, humanpath in ${its}.` +
        (smooth
          ? " Yours came in small steps, as from a trackpad, so each stroke is 100 pixels. humanpath only imitates wheels with notches."
          : ""),
    });
  }

  own.addEventListener(
    "wheel",
    (event) => {
      if (!own.classList.contains("active") || !event.deltaY || event.ctrlKey || event.shiftKey) return;
      // At its ends the pane hands over to the page.
      const atEnd =
        event.deltaY > 0
          ? own.scrollTop + own.clientHeight >= own.scrollHeight - 1
          : own.scrollTop <= 0;
      if (atEnd && !recording) return;
      if (!recording) {
        stop();
        earlier = [];
        recording = { notches: [], begin: event.timeStamp, start: own.scrollTop, left: 0 };
        result.textContent = "";
      }
      const count = atEnd ? 0 : readWheel(event);
      if (!recording.notches.length) recording.begin = event.timeStamp;
      const time = (event.timeStamp - recording.begin) / 1000;
      for (let i = 0; i < Math.abs(count); i++) recording.notches.push({ time, step: Math.sign(count) });
      shown = [show(recording.notches, "ink")];
      clearTimeout(recording.waiting);
      recording.waiting = setTimeout(finishOwn, STOPPED);
      request();
    },
    { passive: true },
  );

  // The pane scrolls only while it has the focus. Otherwise it would catch everybody who
  // scrolls past it.
  own.addEventListener("focus", () => library && own.classList.add("active"));
  own.addEventListener("blur", () => own.classList.remove("active"));
  own.addEventListener("pointerleave", () => own.blur());
  own.addEventListener("keydown", (event) => event.key === "Escape" && own.blur());

  // ---- start ----

  /** One line per person: a scroll of about 12 notches that they made. */
  function fillPanes() {
    const rows = library.people.map((person, index) => {
      const example = person.scrolls
        .filter(({ down, gaps }) => down && gaps.reduce((a, b) => a + b, 0) < PEOPLE_SECONDS)
        .reduce((best, one) => (Math.abs(one.distance - 12) < Math.abs(best.distance - 12) ? one : best));
      let time = 0;
      const notches = example.steps.map((step, i) => ({ time: (time += i ? example.gaps[i - 1] : 0), step }));
      const drawing = drawStrokes(notches, {
        color: "var(--ink)", width: 140, height: 76, seconds: PEOPLE_SECONDS, reach: 12,
      });
      return `<li><span>Person ${index + 1}<small>${person.scrolls.length} scrolls</small></span>${drawing}</li>`;
    });
    for (const pane of [own, ours]) pane.innerHTML = `<ol>${rows.join("")}</ol>`;
  }

  new ResizeObserver(request).observe(chart);
  document.fonts.ready.then(request);

  const observer = new IntersectionObserver(
    async ([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      try {
        const response = await fetch("assets/scrolling.bin");
        if (!response.ok) throw new Error(response.statusText);
        library = await decodeScrolling(await response.arrayBuffer());
      } catch {
        result.textContent =
          "The recordings did not load, so this demo cannot run. Reload the page to try again.";
        return;
      }
      fillPanes();
      scrollButton.disabled = readButton.disabled = false;
      own.tabIndex = 0;
      if (!shown.length) shown = pair(scroll(library, 12), []);
      request();
    },
    { rootMargin: "1200px" },
  );
  observer.observe(demo);
}

function setUpComparison() {
  const table = $(".wheel-comparison");
  const rows = [...table.querySelectorAll("[data-scroll]")];
  const picker = $(".wheel-picker");
  let number = 0;
  let data = null;

  // The narrow layout turns rows into grids, which would hide them from screen readers.
  const roles = { thead: "rowgroup", tbody: "rowgroup", tr: "row", td: "cell" };
  table.role = "table";
  for (const [tag, role] of Object.entries(roles))
    for (const element of table.querySelectorAll(tag)) element.role = role;
  for (const element of table.querySelectorAll("th"))
    element.role = element.scope === "col" ? "columnheader" : "rowheader";

  function draw() {
    const scrolls = rows.map((row) => {
      const flat = data.scrolls[row.dataset.scroll][number];
      return Array.from({ length: flat.length / 2 }, (_, i) => ({
        time: flat[2 * i] / 1000,
        step: flat[2 * i + 1],
      }));
    });
    const seconds = Math.max(...scrolls.map(durationOf));
    const ranges = scrolls.map((notches) => rangeOf(strokesOf(notches)));
    const reach = Math.max(...ranges.map(([low, high]) => high - low));
    rows.forEach((row, i) => {
      const color = row.classList.contains("ours") ? "var(--pink)" : "var(--ink)";
      const drawing = drawStrokes(scrolls[i], { color, width: 480, height: 60, seconds, reach });
      row.querySelector(".strokes").innerHTML = drawing;
    });
    const way = data.notches[number] > 0 ? "down" : "up";
    picker.querySelector("[role=status]").textContent =
      `This is scroll ${number + 1} of ${data.notches.length}: ` +
      `${inNotches(Math.abs(data.notches[number]))} ${way}, drawn over ${seconds.toFixed(1)} s.`;
  }

  const step = (by) => () => {
    number = (number + by + data.notches.length) % data.notches.length;
    draw();
  };
  const [previous, next] = picker.querySelectorAll("button");
  previous.addEventListener("click", step(-1));
  next.addEventListener("click", step(1));

  const observer = new IntersectionObserver(
    async ([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      const response = await fetch("assets/scrolling-benchmark.json").catch(() => null);
      if (!response?.ok) return;
      data = await response.json();
      table.classList.add("with-strokes");
      for (const part of [picker, $(".wheel-note"), table.querySelector(".extra")]) part.hidden = false;
      for (const row of rows) {
        const drawing = document.createElement("span");
        drawing.className = "strokes";
        row.querySelector("th").append(drawing);
      }
      draw();
    },
    { rootMargin: "1200px" },
  );
  observer.observe(table);
}

setUpDemo();
setUpComparison();
