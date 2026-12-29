// What the drawings on this page have in common.

const root = document.documentElement;

/** The colors of the current theme, for the canvases. */
function readPalette() {
  const style = getComputedStyle(root);
  const read = (name) => style.getPropertyValue(name).trim();
  return { ink: read("--ink"), pink: read("--pink"), halo: read("--halo") };
}

/** A palette that stays current. `redraw` is called whenever it changes. */
export function followPalette(redraw) {
  const palette = readPalette();
  root.addEventListener("themechange", () => {
    Object.assign(palette, readPalette());
    redraw();
  });
  return palette;
}

/** Match a canvas to its size on the page and clear it. */
export function fit(canvas) {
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
