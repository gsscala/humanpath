"""Download the compared generators at the versions listed in ``rivals.json``.

    python benchmark/scrolling/fetch_rivals.py

Needs git and npm. Nothing downloaded is run outside a sandbox: npm's install scripts are
off and esbuild only reads the JavaScript.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from work import HERE, RIVALS

# esbuild, and what the JavaScript generators import at run time. The browser drivers they
# import are left out, because generators_js.mjs stands in for the browser.
NPM_PACKAGES = (
    "esbuild@0.28.2",
    "bezier-js@6.1.4",
    "debug@4.4.3",
    "tslib@2.8.1",
    "@ulixee/commons@2.0.0-alpha.34",
    "@ulixee/unblocked-specification@2.0.0-alpha.34",
)
BROWSER_DRIVERS = (
    "ghost-cursor",
    "phantomwright-driver",
    "playwright",
    "playwright-core",
    "puppeteer",
    "../puppeteer-humanize/*",
)
JAVASCRIPT_ENTRIES = {
    "ghost-cursor": ["src/spoof.ts"],
    "webcmd": [
        "src/browser/humanizer/scroll.ts",
        "src/browser/humanizer/config.ts",
    ],
    "hero": ["plugins/default-human-emulator/index.ts"],
    "openchrome": ["src/stealth/human-behavior.ts"],
    "phantomwright": ["dist/index.cjs"],
    "Imposter": ["src/Imposter.ts"],
    "humanjs": ["packages/core/src/index.ts"],
    "definitely-not-a-robot": ["src/index.ts"],
    "ghost-scroll": ["ghost-scroll.mjs"],
    "nativewright": ["src/human.js"],
    "shy-mouse": ["ShyMouse.js"],
    "wayfern-humanize": ["src/scroll.js"],
    "human-control.js": ["human-mouse.mjs", "persona.mjs"],
    "human-behavior-simulation-kit": ["src/utils/scrolling.ts"],
    "human-cursor": ["src/spoof.ts"],
}


def checkout(name: str, url: str, commit: str) -> None:
    folder = RIVALS / name

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(folder), *args], check=True)

    folder.mkdir(parents=True, exist_ok=True)
    git("init", "--quiet")
    git("fetch", "--quiet", "--depth=1", url, commit)
    git("checkout", "--quiet", "FETCH_HEAD")
    print(name, flush=True)


def install(packages: list[str]) -> None:
    npm = RIVALS / "npm"
    npm.mkdir(parents=True, exist_ok=True)
    options = ("--ignore-scripts", "--no-audit", "--no-fund", "--save-exact")
    subprocess.run(
        ["npm", "install", "--silent", "--prefix", npm, *options, *packages],
        check=True,
    )


def bundle(name: str, entries: list[str]) -> None:
    """Turn the parts of a JavaScript generator that scroll into one file for node."""
    npm = RIVALS / "npm"
    if len(entries) == 1:
        source = [RIVALS / name / entries[0]]
        exports = None
    else:
        source = ["--loader=ts"]
        exports = "\n".join(f'export * from "./{entry}"' for entry in entries)
    subprocess.run(
        [
            npm / "node_modules/.bin/esbuild",
            *source,
            "--bundle",
            "--platform=node",
            "--format=cjs",
            "--log-level=error",
            *(f"--external:{driver}" for driver in BROWSER_DRIVERS),
            # The repositories' own settings extend packages that are not installed.
            '--tsconfig-raw={"compilerOptions": {"experimentalDecorators": true}}',
            f"--outfile={npm / name}.cjs",
        ],
        input=exports,
        cwd=RIVALS / name,  # What the paths above are relative to.
        text=True,
        env={**os.environ, "NODE_PATH": str(npm / "node_modules")},
        check=True,
    )
    print(f"{name} bundled", flush=True)


def main() -> None:
    rivals = json.loads((HERE / "rivals.json").read_text())
    packages = {name: rival for name, rival in rivals.items() if "npm" in rival}
    with ThreadPoolExecutor(4) as pool:
        checkouts = [
            pool.submit(checkout, name, rival["url"], rival["commit"])
            for name, rival in rivals.items()
            if name not in packages
        ]
    for done in checkouts:
        done.result()  # Raises what went wrong.

    pinned = [f"{rival['npm']}@{rival['version']}" for rival in packages.values()]
    install([*NPM_PACKAGES, *pinned])
    for name, rival in packages.items():
        installed = RIVALS / "npm/node_modules" / rival["npm"]
        shutil.copytree(installed, RIVALS / name, dirs_exist_ok=True)
    # Imposter imports ghost-scroll from a folder next to its own that it leaves out.
    shutil.copytree(
        RIVALS / "ghost-scroll",
        RIVALS / "Imposter/ghost-scroll",
        ignore=shutil.ignore_patterns(".git"),
        dirs_exist_ok=True,
    )
    for name, entries in JAVASCRIPT_ENTRIES.items():
        bundle(name, entries)


if __name__ == "__main__":
    main()
