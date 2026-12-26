"""Map images and the game-to-minimap coordinate transform.

Map images and transform values come from valorant-api.com (a community API).
They are downloaded on first use into .cache/, which git ignores, so no Riot
artwork is stored in this repository.

Transform: GRID positions are in-game units (centimetres). For a map with
multipliers (xm, ym) and offsets (xa, ya), the minimap point as a fraction of
the image is
    u = game_y * xm + xa      (left to right)
    v = game_x * ym + ya      (top to bottom)
Note that game y drives the image's horizontal axis and game x the vertical.
"""

import json
import pathlib

import requests

CACHE = pathlib.Path(__file__).resolve().parent / ".cache" / "maps"
API = "https://valorant-api.com/v1/maps"


def _load_index():
    CACHE.mkdir(parents=True, exist_ok=True)
    index_file = CACHE / "maps.json"
    if not index_file.exists():
        resp = requests.get(API, timeout=30)
        resp.raise_for_status()
        index_file.write_text(resp.text, encoding="utf-8")
    data = json.loads(index_file.read_text(encoding="utf-8"))["data"]
    return {m["displayName"].lower(): m for m in data if m.get("xMultiplier")}


_INDEX = None


def map_info(map_name):
    """Transform values and image for a GRID map name such as "pearl"."""
    global _INDEX
    if _INDEX is None:
        _INDEX = _load_index()
    info = _INDEX.get(map_name.lower())
    if info is None:
        raise KeyError(f"No minimap data for map {map_name!r}")
    return info


def map_image_path(map_name):
    """Local path to the minimap PNG, downloading it once if needed."""
    info = map_info(map_name)
    path = CACHE / f"{map_name.lower()}.png"
    if not path.exists():
        resp = requests.get(info["displayIcon"], timeout=60)
        resp.raise_for_status()
        path.write_bytes(resp.content)
    return path


def to_minimap(map_name, x, y):
    """Convert game coordinates to (u, v) fractions of the minimap image (0..1)."""
    info = map_info(map_name)
    u = y * info["xMultiplier"] + info["xScalarToAdd"]
    v = x * info["yMultiplier"] + info["yScalarToAdd"]
    return u, v
