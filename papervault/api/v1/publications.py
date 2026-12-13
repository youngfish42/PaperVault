from __future__ import annotations

from dataclasses import asdict
from typing import List
from urllib.parse import quote, urlencode
from xml.sax.saxutils import escape

from flask import Blueprint, Response, current_app, jsonify, render_template, request, url_for

from ...schemas import ConfYear, PublicationOut
from ...services.publication_catalog import (
    OTHER_CATEGORY_EN,
    OTHER_CATEGORY_ZH,
    category_maps,
    publication_list,
)

bp = Blueprint("publications_v1", __name__)
page_bp = Blueprint("publication_pages", __name__)


def _items():
    repo = current_app.extensions["paper_repository"]
    repo.ensure_loaded()
    return publication_list(repo.conference_stats())


def _search_url(name: str) -> str:
    value = f'"{name}"' if any(char.isspace() for char in name) else name
    return "/#/advanced?" + urlencode(
        {"q": f"SO={value}", "run": "1"}, quote_via=quote
    )


@bp.get("/publications")
def list_publications():
    items: List[PublicationOut] = []
    for item in _items():
        items.append(
            PublicationOut(
                name=item.name,
                full_name=item.full_name,
                category_zh=item.category_zh,
                category_en=item.category_en,
                homepage=item.homepage,
                paper_count=item.paper_count,
                code_count=item.code_count,
                years=[
                    ConfYear(year=year, count=count)
                    for year, count in item.years.items()
                ],
            )
        )
    return jsonify({"items": [item.model_dump() for item in items], "total": len(items)})


def _page_copy(lang: str) -> dict:
    if lang == "en":
        return {
            "title": "Publication Catalog | PaperVault",
            "heading": "Publication Catalog",
            "intro": "Explore the conferences and journals indexed by PaperVault, including official names, research areas, paper counts, open-source code coverage, and indexed years.",
            "series": "Publication series",
            "papers": "Papers indexed",
            "code": "Papers with code",
            "search": "Search by name or acronym",
            "category": "Category",
            "all_categories": "All categories",
            "name": "Full name",
            "acronym": "Acronym",
            "paper_count": "Papers",
            "code_count": "Papers with code",
            "years": "Indexed years",
            "actions": "Actions",
            "official": "Official website",
            "search_results": "Search papers",
            "search_aria": "Search papers for",
            "official_aria": "Visit the official website of",
            "matching": "matching publications",
            "home": "Home",
            "advanced": "Advanced search",
            "docs": "Developer docs",
        }
    return {
        "title": "刊物目录 | PaperVault",
        "heading": "刊物目录",
        "intro": "查阅 PaperVault 已收录的会议与期刊，包括官方全称、研究领域、论文与开源代码数量，以及收录年份。",
        "series": "刊物系列",
        "papers": "收录论文",
        "code": "含代码论文",
        "search": "搜索刊物全称或简称",
        "category": "分类",
        "all_categories": "全部分类",
        "name": "刊物全称",
        "acronym": "刊物缩写",
        "paper_count": "论文数",
        "code_count": "含代码论文",
        "years": "收录年份",
        "actions": "操作",
        "official": "官方网站",
        "search_results": "检索论文",
        "search_aria": "检索以下刊物的论文：",
        "official_aria": "访问以下刊物的官方网站：",
        "matching": "个匹配刊物",
        "home": "首页",
        "advanced": "高级搜索",
        "docs": "开发者文档",
    }


@page_bp.get("/publications")
def catalog_page():
    lang = request.args.get("lang", "zh")
    if lang not in {"zh", "en"}:
        lang = "zh"
    items = _items()
    copy = _page_copy(lang)
    rows = []
    for item in items:
        years = sorted(int(year) for year in item.years)
        year_range = str(years[0]) if years and years[0] == years[-1] else (
            f"{years[0]}–{years[-1]}" if years else "—"
        )
        search_url = _search_url(item.name)
        rows.append(
            {
                **asdict(item),
                "category": item.category_zh if lang == "zh" else item.category_en,
                "year_range": year_range,
                "search_url": search_url,
                "absolute_search_url": url_for("_root", _external=True) + search_url[1:],
            }
        )

    category_maps_zh, category_maps_en = category_maps()
    categories = [
        {
            "value": en,
            "label": zh if lang == "zh" else en,
        }
        for zh, en in zip(category_maps_zh.keys(), category_maps_en.keys())
    ]
    if any(item.category_en == OTHER_CATEGORY_EN for item in items):
        categories.append(
            {
                "value": OTHER_CATEGORY_EN,
                "label": OTHER_CATEGORY_ZH if lang == "zh" else OTHER_CATEGORY_EN,
            }
        )

    canonical = url_for("publication_pages.catalog_page", lang=lang, _external=True)
    structured_data = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": copy["title"],
        "description": copy["intro"],
        "url": canonical,
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(rows),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": index,
                    "name": f"{row['full_name']} ({row['name']})",
                    "url": row["homepage"] or row["absolute_search_url"],
                }
                for index, row in enumerate(rows, start=1)
            ],
        },
    }
    return render_template(
        "publications.html",
        lang=lang,
        copy=copy,
        rows=rows,
        categories=categories,
        total_series=len(rows),
        total_papers=sum(item.paper_count for item in items),
        total_code=sum(item.code_count for item in items),
        canonical=canonical,
        zh_url=url_for("publication_pages.catalog_page", lang="zh", _external=True),
        en_url=url_for("publication_pages.catalog_page", lang="en", _external=True),
        structured_data=structured_data,
    )


@page_bp.get("/sitemap.xml")
def sitemap():
    urls = [
        url_for("_root", _external=True),
        url_for("publication_pages.catalog_page", lang="zh", _external=True),
        url_for("publication_pages.catalog_page", lang="en", _external=True),
    ]
    body = "".join(f"<url><loc>{escape(url)}</loc></url>" for url in urls)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{body}</urlset>"
    )
    return Response(xml, mimetype="application/xml")
