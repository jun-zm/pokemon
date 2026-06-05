from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles


# 项目根目录：backend/main.py 的上一级就是项目根目录。
ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "poken.json"
ASSET_DIR = ROOT / "assert"

app = FastAPI(title="Pokemon Pokedex API")

# 允许 Vite 开发服务器跨域访问后端接口。
# 生产环境部署时，可以把 allow_origins 改成正式网站域名。
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 将本地图片目录挂载成静态资源服务。
# 例如 assert/0001/pixel/妙蛙种子.png 会变成 /assets/0001/pixel/妙蛙种子.png。
app.mount("/assets", StaticFiles(directory=ASSET_DIR), name="assets")


def asset_url(*parts: str) -> str:
    """生成浏览器可访问的图片 URL，并处理中文文件名的 URL 编码。"""
    encoded_parts = [quote(str(part).replace("\\", "/"), safe="/") for part in parts]
    return "/assets/" + "/".join(encoded_parts)


@lru_cache(maxsize=1)
def load_pokemon() -> list[dict]:
    """读取并缓存宝可梦数据，避免每次请求都重新解析 JSON 文件。"""
    pokemon_list = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return [normalize_pokemon(item) for item in pokemon_list]


def normalize_pokemon(item: dict) -> dict:
    """把原始 JSON 数据整理成前端需要的稳定结构。"""
    pokemon_id = str(item["id"]).zfill(4)
    name = item["name"]
    default_image = f"{name}.png"

    return {
        "id": pokemon_id,
        "name": name,
        "types": item.get("types", []),
        "height": item.get("height", ""),
        "category": item.get("category", ""),
        "weight": item.get("weight", ""),
        "abilities": item.get("abilities", []),
        "descriptions": item.get("descriptions", []),
        "images": {
            "default": asset_url(pokemon_id, default_image),
            "pixel": asset_url(pokemon_id, "pixel", default_image),
        },
    }


def normalize_text(value: str) -> str:
    """搜索前统一去掉空白并转成小写，方便做简单模糊匹配。"""
    return "".join(str(value).split()).lower()


def matches_query(pokemon: dict, query: str) -> bool:
    """判断一只宝可梦是否匹配搜索关键词。"""
    keyword = normalize_text(query)
    if not keyword:
        return True

    # 当前支持按编号、名称、属性和分类搜索。
    searchable_values = [
        pokemon["id"],
        pokemon["name"],
        *pokemon.get("types", []),
        pokemon.get("category", ""),
    ]
    return any(keyword in normalize_text(value) for value in searchable_values)


@app.get("/api/health")
def health() -> dict[str, str]:
    """健康检查接口，用来确认后端服务是否启动成功。"""
    return {"status": "ok"}


@app.get("/api/pokemon")
def list_pokemon(q: str = Query(default="", description="Search by id, name, type, or category")) -> list[dict]:
    """返回宝可梦列表；传入 q 时返回搜索结果。"""
    pokemon_list = load_pokemon()
    return [pokemon for pokemon in pokemon_list if matches_query(pokemon, q)]


@app.get("/api/pokemon/{pokemon_id}")
def get_pokemon(pokemon_id: str) -> dict:
    """按编号获取单只宝可梦详情。"""
    normalized_id = str(pokemon_id).zfill(4)
    for pokemon in load_pokemon():
        if pokemon["id"] == normalized_id:
            return pokemon
    raise HTTPException(status_code=404, detail="Pokemon not found")
