// Dark unless the visitor chose the light theme. This runs before the page is drawn, so that
// the other theme never flashes up.

const root = document.documentElement;

function applyTheme(name) {
  root.dataset.theme = name;
  const paint = () => {
    const color = getComputedStyle(root).getPropertyValue("--hero").trim();
    document.querySelector('meta[name="theme-color"]').content = color;
    const button = document.querySelector(".theme");
    if (!button) return;
    button.textContent = name === "dark" ? "Light theme" : "Dark theme";
    button.hidden = false;
  };
  paint();
  document.addEventListener("DOMContentLoaded", paint, { once: true });
  root.dispatchEvent(new Event("themechange"));
}

let saved = null;
try {
  saved = localStorage.getItem("theme");
} catch {
  // Storage can be blocked. The switch then lasts until the page is closed.
}
applyTheme(saved === "light" ? "light" : "dark");

document.addEventListener("click", (event) => {
  if (!event.target.closest(".theme")) return;
  const name = root.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(name);
  try {
    localStorage.setItem("theme", name);
  } catch {
    // See above.
  }
});
