"""Download the compared generators at the versions listed in ``rivals.json``.

python benchmark/fetch_rivals.py
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from work import HERE, RIVALS


def checkout(folder: Path, url: str, commit: str) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(folder), *args], check=True)

    folder.mkdir(parents=True, exist_ok=True)
    git("init", "--quiet")
    git("fetch", "--quiet", "--depth=1", url, commit)
    git("checkout", "--quiet", "FETCH_HEAD")


def download(path: Path, url: str, sha256: str) -> None:
    with urlopen(url) as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest() != sha256:
        raise ValueError(f"{url} is not the version that was benchmarked")
    path.write_bytes(content)


def fetch(name: str, rival: dict) -> None:
    checkout(RIVALS / name, rival["url"], rival["commit"])
    for path, source in rival.get("files", {}).items():
        download(RIVALS / name / path, **source)
    print(name, flush=True)


def main() -> None:
    rivals = json.loads((HERE / "rivals.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, rivals, rivals.values()))


if __name__ == "__main__":
    main()
