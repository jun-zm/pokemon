#!/usr/bin/env python3
"""Download pixel sprites for local Pokemon entries."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "poken.json"
ASSERT_DIR = ROOT / "assert"
SPRITE_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{number}.png"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0 Safari/537.36"
)


def fetch(url: str, retries: int = 3) -> bytes:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            request = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(request, timeout=30) as response:
                return response.read()
        except (HTTPError, URLError, TimeoutError) as exc:
            last_error = exc
            if attempt < retries - 1:
                time.sleep(0.8 * (attempt + 1))
    if last_error:
        raise last_error
    raise RuntimeError(f"failed to fetch {url}")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

    pokemon_list = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    downloaded = 0
    skipped = 0
    failed: list[str] = []

    for pokemon in pokemon_list:
        pokemon_id = str(pokemon["id"]).zfill(4)
        number = int(pokemon_id)
        name = pokemon["name"]
        target_dir = ASSERT_DIR / pokemon_id / "pixel"
        target_file = target_dir / f"{name}.png"

        if target_file.exists() and target_file.stat().st_size > 0:
            skipped += 1
            continue

        url = SPRITE_URL.format(number=number)
        try:
            image = fetch(url)
            target_dir.mkdir(parents=True, exist_ok=True)
            target_file.write_bytes(image)
            downloaded += 1
            print(f"downloaded {pokemon_id} {name}")
        except Exception as exc:
            failed.append(f"{pokemon_id} {name}: {exc}")

    print(f"downloaded: {downloaded}")
    print(f"skipped: {skipped}")
    print(f"failed: {len(failed)}")
    for item in failed:
        print(item)

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
