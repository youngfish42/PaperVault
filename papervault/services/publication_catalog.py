from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple
from urllib.parse import quote, urlencode

from .papers import ConferenceStats

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "conf" / "publication_series.json"
OTHER_CATEGORY_ZH = "其他"
OTHER_CATEGORY_EN = "Others"


@dataclass(frozen=True, slots=True)
class PublicationMetadata:
    name: str
    full_name: str
    category_zh: str
    category_en: str
    homepage: Optional[str]


@dataclass(frozen=True, slots=True)
class PublicationInfo:
    name: str
    full_name: str
    category_zh: str
    category_en: str
    homepage: Optional[str]
    paper_count: int
    code_count: int
    years: Dict[str, int]


@lru_cache(maxsize=1)
def _registry() -> dict:
    data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    categories = data.get("categories")
    series = data.get("series")
    if not isinstance(categories, list) or not isinstance(series, dict):
        raise ValueError("Publication registry must contain categories and series")
    for category in categories:
        if not category.get("zh") or not category.get("en"):
            raise ValueError("Publication category requires zh and en labels")
        for name in category.get("series", []):
            if name not in series:
                raise ValueError(f"Missing publication metadata for {name}")
    for name, metadata in series.items():
        if not metadata.get("full_name"):
            raise ValueError(f"Missing full name for {name}")
        homepage = metadata.get("homepage")
        if homepage and not re.match(r"^https?://", homepage):
            raise ValueError(f"Invalid homepage for {name}: {homepage}")
    return data


def category_maps() -> Tuple[Dict[str, list], Dict[str, list]]:
    categories = _registry()["categories"]
    zh = {category["zh"]: list(category["series"]) for category in categories}
    en = {category["en"]: list(category["series"]) for category in categories}
    return zh, en


def publication_search_url(name: str, *, base_url: str = "") -> str:
    value = f'"{name}"' if any(char.isspace() for char in name) else name
    return base_url.rstrip("/") + "/#/advanced?" + urlencode(
        {"q": f"SO={value}", "run": "1"}, quote_via=quote
    )


def publication_metadata(name: str) -> PublicationMetadata:
    normalized = name.strip().upper()
    data = _registry()
    raw = data["series"].get(normalized, {})
    category_zh = OTHER_CATEGORY_ZH
    category_en = OTHER_CATEGORY_EN
    for category in data["categories"]:
        if normalized in category["series"]:
            category_zh = category["zh"]
            category_en = category["en"]
            break
    return PublicationMetadata(
        name=normalized,
        full_name=raw.get("full_name") or normalized,
        category_zh=category_zh,
        category_en=category_en,
        homepage=raw.get("homepage"),
    )


def publication_list(stats: Iterable[ConferenceStats]) -> list[PublicationInfo]:
    items = []
    for stat in stats:
        metadata = publication_metadata(stat.name)
        items.append(
            PublicationInfo(
                name=metadata.name,
                full_name=metadata.full_name,
                category_zh=metadata.category_zh,
                category_en=metadata.category_en,
                homepage=metadata.homepage,
                paper_count=stat.total,
                code_count=stat.code_count,
                years=dict(stat.years),
            )
        )
    return items
