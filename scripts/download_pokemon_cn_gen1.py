#!/usr/bin/env python3
"""Download Pokemon images and details from the official China Pokedex."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen


POKEDEX_URL = "https://pokedex.pokemon.cn/play/pokedex/{number:04d}"
DEFAULT_START = 1
DEFAULT_LIMIT = 151
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0 Safari/537.36"
)


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def text(self) -> str:
        return normalize_space("".join(self.parts))


@dataclass
class PokemonImage:
    url: str
    file: str = ""
    form_name: str = ""
    types: list[str] | None = None

    def as_json(self) -> dict[str, object]:
        return {
            "file": self.file,
            "url": self.url,
            "form_name": self.form_name,
            "types": self.types or [],
        }


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def text_content(fragment: str) -> str:
    parser = TextExtractor()
    parser.feed(fragment)
    return parser.text()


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


def resolve_url(page_url: str, resource_url: str) -> str:
    absolute_url = urljoin(page_url, resource_url)
    page_parts = urlparse(page_url)
    resource_parts = urlparse(absolute_url)

    if (
        resource_parts.netloc == "www.pokemon.cn"
        and resource_parts.path.startswith("/play/resources/pokedex/img/pm/")
    ):
        resource_parts = resource_parts._replace(
            scheme=page_parts.scheme,
            netloc=page_parts.netloc,
        )
        return urlunparse(resource_parts)

    return absolute_url


def between(html: str, start_marker: str, end_marker: str) -> str:
    start = html.find(start_marker)
    if start == -1:
        return ""
    end = html.find(end_marker, start + len(start_marker))
    if end == -1:
        return html[start:]
    return html[start:end]


def find_text(pattern: str, html: str) -> str:
    match = re.search(pattern, html, re.DOTALL | re.IGNORECASE)
    return text_content(match.group(1)) if match else ""


def find_all_text(pattern: str, html: str) -> list[str]:
    values: list[str] = []
    for match in re.finditer(pattern, html, re.DOTALL | re.IGNORECASE):
        value = text_content(match.group(1))
        if value:
            values.append(value)
    return values


def unique(values: Iterable[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        if value and value not in seen:
            result.append(value)
            seen.add(value)
    return result


def safe_filename(name: str, suffix: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().strip(".")
    if not cleaned:
        cleaned = "pokemon"
    return f"{cleaned}{suffix}"


def image_suffix(image_url: str) -> str:
    suffix = Path(urlparse(image_url).path).suffix.lower()
    return suffix if suffix else ".png"


def parse_types(html: str) -> list[str]:
    block = between(html, "pokemon-main__upper-left", "pokemon-main__bottom-left")
    return find_all_text(r'<div class="pokemon-type__type[^"]*"[^>]*>(.*?)</div>', block)


def parse_weaknesses(html: str) -> list[str]:
    block = between(html, "pokemon-main__bottom-left", "pokemon-main__right")
    return find_all_text(r'<div class="pokemon-weakness__btn[^"]*"[^>]*>(.*?)</div>', block)


def parse_profile_value(html: str, field: str) -> str:
    return find_text(
        rf'<div class="pokemon-info__{field}">.*?'
        r'<span class="pokemon-info__value[^"]*">(.*?)</span>',
        html,
    )


def parse_gender(html: str) -> list[str]:
    block_match = re.search(
        r'<div class="pokemon-info__gender">(.*?)</div>',
        html,
        re.DOTALL | re.IGNORECASE,
    )
    if not block_match:
        return []

    block = block_match.group(1)
    genders: list[str] = []
    if "icon_male" in block:
        genders.append("雄性")
    if "icon_female" in block:
        genders.append("雌性")

    text = text_content(block)
    if not genders and text and text != "性别":
        genders.append(text.replace("性别", "", 1).strip())

    return genders


def parse_abilities(html: str) -> list[dict[str, str]]:
    abilities: list[dict[str, str]] = []
    for block in re.findall(
        r'<div class="pokemon-info__ability_info"[\s\S]*?</div>\s*</transition>',
        html,
        re.IGNORECASE,
    ):
        name = find_text(
            r'<span class="pokemon-info__value pokemon-info__value--title[^"]*">(.*?)</span>',
            block,
        )
        description = find_text(
            r'<span class="pokemon-info__value pokemon-info__value--body[^"]*">(.*?)</span>',
            block,
        )
        if name:
            abilities.append({"name": name, "description": description})

    if abilities:
        return abilities

    block_match = re.search(
        r'<div class="pokemon-info__abilities">(.*?)</div>',
        html,
        re.DOTALL | re.IGNORECASE,
    )
    if not block_match:
        return []

    names = find_all_text(
        r'<span class="pokemon-info__value[^"]*">(.*?)</span>',
        block_match.group(1),
    )
    return [{"name": name, "description": ""} for name in names]


def parse_descriptions(html: str) -> list[str]:
    return unique(
        find_all_text(r'<p class="pokemon-story__body[^"]*"[^>]*>(.*?)</p>', html)
    )


def parse_stats(html: str) -> dict[str, int]:
    stats: dict[str, int] = {}
    for scale_block, title_block in re.findall(
        r'<div class="pokemon-status">\s*'
        r'<div class="pokemon-status__scale-box">(.*?)</div>\s*'
        r'<div class="pokemon-status__title[^"]*">(.*?)</div>\s*</div>',
        html,
        re.DOTALL | re.IGNORECASE,
    ):
        name = text_content(title_block)
        value = len(re.findall(r'class="[^"]*\bd\d+\b', scale_block))
        if name:
            stats[name] = value
    return stats


def parse_style_boxes(html: str, page_url: str) -> list[PokemonImage]:
    style_block = between(html, "pokemon-detail__style", "pokemon-detail__evolutions")
    images: list[PokemonImage] = []

    for box in re.findall(
        r'<div class="pokemon-style-box">([\s\S]*?)</a>\s*</div>',
        style_block,
        re.IGNORECASE,
    ):
        src = find_text(r'<img class="pokemon-style-box__img" src="([^"]+)"', box)
        if not src:
            continue
        form_name = find_text(
            r'<span class="pokemon-style-box__subname[^"]*">(.*?)</span>',
            box,
        )
        types = find_all_text(
            r'<div class="pokemon-style-box__type[^"]*"[^>]*>(.*?)</div>',
            box,
        )
        images.append(
            PokemonImage(
                url=resolve_url(page_url, src),
                form_name=form_name,
                types=types,
            )
        )

    return images


def parse_images(html: str, page_url: str, base_types: list[str]) -> list[PokemonImage]:
    main_src = find_text(r'<img class="pokemon-img__front" src="([^"]+)"', html)
    images: list[PokemonImage] = []
    if main_src:
        images.append(
            PokemonImage(
                url=resolve_url(page_url, main_src),
                form_name="",
                types=base_types,
            )
        )

    images.extend(parse_style_boxes(html, page_url))

    by_url: dict[str, PokemonImage] = {}
    for image in images:
        if image.url not in by_url:
            by_url[image.url] = image
        elif image.form_name and not by_url[image.url].form_name:
            by_url[image.url].form_name = image.form_name
        elif image.types and not by_url[image.url].types:
            by_url[image.url].types = image.types

    return list(by_url.values())


def parse_evolution_chain(html: str) -> list[dict[str, object]]:
    block = between(html, "pokemon-detail__evolutions", "pokemon-detail__sns")
    chain: list[dict[str, object]] = []
    seen = set()

    for number, item in re.findall(
        r'<a href="/play/pokedex/(\d{4})">([\s\S]*?)</a>',
        block,
        re.IGNORECASE,
    ):
        name = find_text(
            r'<p class="pokemon-evolution-item__info-name[^"]*">(.*?)</p>',
            item,
        )
        if not name or number in seen:
            continue
        seen.add(number)
        types = find_all_text(
            r'<div class="pokemon-evolution-item__info-type[^"]*"[^>]*>(.*?)</div>',
            item,
        )
        chain.append({"id": number, "name": name, "types": types})

    return chain


def parse_pokemon_page(html_bytes: bytes, page_url: str) -> dict[str, object]:
    html = html_bytes.decode("utf-8", errors="replace")
    number = find_text(r'<p class="pokemon-slider__main-no[^"]*">(.*?)</p>', html)
    name = find_text(r'<p class="pokemon-slider__main-name[^"]*">(.*?)</p>', html)
    types = parse_types(html)
    images = parse_images(html, page_url, types)

    return {
        "id": number,
        "name": name,
        "source_url": page_url,
        "types": types,
        "weaknesses": parse_weaknesses(html),
        "height": parse_profile_value(html, "height"),
        "category": parse_profile_value(html, "category"),
        "weight": parse_profile_value(html, "weight"),
        "gender": parse_gender(html),
        "abilities": parse_abilities(html),
        "descriptions": parse_descriptions(html),
        "stats": parse_stats(html),
        "evolution_chain": parse_evolution_chain(html),
        "images": images,
    }


def assign_image_files(
    pokemon_id: str,
    name: str,
    images: list[PokemonImage],
    out_dir: Path,
) -> None:
    for index, image in enumerate(images):
        suffix = image_suffix(image.url)
        image_name = name if index == 0 else f"{name}-{index}"
        image_dir = out_dir / pokemon_id
        if index > 0:
            image_dir = image_dir / "special"
        image.file = (image_dir / safe_filename(image_name, suffix)).as_posix()


def download_images(images: list[PokemonImage], overwrite: bool) -> None:
    for image in images:
        path = Path(image.file)
        if path.exists() and not overwrite:
            print(f"skip image {path}")
            continue

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(fetch(image.url))
        print(f"saved image {path}")


def pokemon_to_json(pokemon: dict[str, object]) -> dict[str, object]:
    result = dict(pokemon)
    images = result.pop("images")
    if not isinstance(images, list):
        result["images"] = []
        return result

    image_records = [
        image.as_json() if isinstance(image, PokemonImage) else image for image in images
    ]
    result["image_file"] = image_records[0]["file"] if image_records else ""
    result["image_url"] = image_records[0]["url"] if image_records else ""
    result["images"] = image_records
    return result


def clear_outputs(out_dir: Path, json_path: Path) -> None:
    if out_dir.exists():
        for path in out_dir.glob("*/**/*.png"):
            path.unlink()
    if json_path.exists():
        json_path.unlink()


def load_existing_records(json_path: Path) -> list[dict[str, object]]:
    if not json_path.exists():
        return []
    return json.loads(json_path.read_text(encoding="utf-8"))


def write_records(records: list[dict[str, object]], json_path: Path) -> None:
    records.sort(key=lambda item: int(str(item["id"])))
    temp_path = json_path.with_suffix(json_path.suffix + ".tmp")
    temp_path.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for attempt in range(5):
        try:
            temp_path.replace(json_path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.5 * (attempt + 1))


def crawl_range(
    start: int,
    limit: int,
    out_dir: Path,
    json_path: Path,
    overwrite: bool,
    sleep_seconds: float,
) -> list[dict[str, object]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    records_by_id: dict[str, dict[str, object]] = {
        str(record["id"]).zfill(4): record for record in load_existing_records(json_path)
    }
    for number in range(start, start + limit):
        page_url = POKEDEX_URL.format(number=number)
        pokemon = parse_pokemon_page(fetch(page_url), page_url)
        pokemon_id = str(pokemon.get("id") or f"{number:04d}").zfill(4)
        name = str(pokemon.get("name", "")).strip()
        if not name:
            raise ValueError(f"could not find Pokemon name for {number:04d}")

        images = pokemon.get("images", [])
        if not isinstance(images, list) or not images:
            raise ValueError(f"could not find Pokemon images for {number:04d} {name}")

        pokemon["id"] = pokemon_id
        assign_image_files(pokemon_id, name, images, out_dir)
        download_images(images, overwrite)
        record = pokemon_to_json(pokemon)
        records_by_id[pokemon_id] = record
        write_records(list(records_by_id.values()), json_path)
        print(f"saved data {record['id']} {record['name']} ({len(images)} image(s))")

        if sleep_seconds > 0 and number < start + limit - 1:
            time.sleep(sleep_seconds)

    return list(records_by_id.values())


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

    parser = argparse.ArgumentParser(
        description=(
            "Download official China Pokedex images by number and merge details "
            "to data/poken.json."
        )
    )
    parser.add_argument("--start", type=int, default=DEFAULT_START, help="first Pokedex number")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="number of Pokemon")
    parser.add_argument("--out-dir", default="assert", help="image output directory")
    parser.add_argument("--json-out", default="data/poken.json", help="output JSON path")
    parser.add_argument("--overwrite", action="store_true", help="replace existing files")
    parser.add_argument("--clear", action="store_true", help="delete existing output PNGs and JSON first")
    parser.add_argument(
        "--sleep",
        type=float,
        default=0.2,
        help="seconds to wait between Pokemon page requests",
    )
    args = parser.parse_args()

    if args.start < 1:
        parser.error("--start must be at least 1")
    if args.limit < 1:
        parser.error("--limit must be at least 1")

    out_dir = Path(args.out_dir)
    json_path = Path(args.json_out)

    if args.clear:
        clear_outputs(out_dir, json_path)

    try:
        records = crawl_range(
            start=args.start,
            limit=args.limit,
            out_dir=out_dir,
            json_path=json_path,
            overwrite=args.overwrite,
            sleep_seconds=args.sleep,
        )
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        print(f"failed: {exc}")
        return 1

    image_count = sum(len(record.get("images", [])) for record in records)
    print(f"saved {len(records)} Pokemon records and {image_count} images")
    print(f"json: {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
