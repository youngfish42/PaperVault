from __future__ import annotations

import json
import re
from pathlib import Path

from papervault.services.publication_catalog import (
    OTHER_CATEGORY_EN,
    OTHER_CATEGORY_ZH,
    _registry,
    publication_metadata,
    publication_search_url,
)


def test_registry_has_complete_metadata_for_all_series():
    data = _registry()
    for name, metadata in data["series"].items():
        assert name
        assert metadata["full_name"]
        assert metadata["homepage"].startswith(("https://", "http://"))


def test_registry_covers_every_configured_publication_series():
    root = Path(__file__).resolve().parents[1]
    registered = set(_registry()["series"])
    configured = set()
    for path in (root / "conf").glob("*_conf.json"):
        for entry in json.loads(path.read_text(encoding="utf-8")):
            configured.add(re.sub(r"\d{4}.*$", "", entry["name"]).strip().upper())

    assert configured
    assert configured <= registered


def test_publication_search_url_matches_catalog_filters():
    assert publication_search_url("ACL") == "/#/advanced?q=SO%3DACL&run=1"
    assert publication_search_url(
        "Workshop W00", base_url="https://papervault.top/"
    ) == "https://papervault.top/#/advanced?q=SO%3D%22Workshop%20W00%22&run=1"


def test_metadata_supports_named_and_unknown_series():
    acl = publication_metadata("acl")
    unknown = publication_metadata("unknown-series")

    assert acl.full_name == "Annual Meeting of the Association for Computational Linguistics"
    assert acl.category_en == "Artificial Intelligence"
    assert unknown.full_name == "UNKNOWN-SERIES"
    assert unknown.category_zh == OTHER_CATEGORY_ZH
    assert unknown.category_en == OTHER_CATEGORY_EN
    assert unknown.homepage is None


def test_conference_stats_include_code_counts(repository_with_sample):
    stats = {item.name: item for item in repository_with_sample.conference_stats()}

    assert stats["ACL"].total == 2
    assert stats["ACL"].code_count == 1
    assert stats["CVPR"].code_count == 0


def test_publications_api_returns_metadata_and_counts(client_with_sample):
    response = client_with_sample.get("/api/v1/publications")

    assert response.status_code == 200
    body = response.get_json()
    assert body["total"] == 6
    acl = next(item for item in body["items"] if item["name"] == "ACL")
    assert acl["full_name"] == "Annual Meeting of the Association for Computational Linguistics"
    assert acl["category_zh"] == "人工智能"
    assert acl["category_en"] == "Artificial Intelligence"
    assert acl["homepage"] == "https://aclanthology.org/venues/acl/"
    assert acl["paper_count"] == 2
    assert acl["code_count"] == 1
    assert acl["years"] == [{"year": "2023", "count": 1}, {"year": "2024", "count": 1}]


def test_catalog_page_is_complete_server_rendered_html(client_with_sample):
    response = client_with_sample.get("/publications?lang=en")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Publication Catalog" in html
    assert "Annual Meeting of the Association for Computational Linguistics" in html
    assert "https://aclanthology.org/venues/acl/" in html
    assert '<span class="full-name">Annual Meeting of the Association for Computational Linguistics</span>' in html
    assert '<a class="full-name"' not in html
    assert '<a class="acronym"' not in html
    assert "<th>Full name</th><th>Acronym</th>" in html
    assert 'class="action-primary"' in html
    assert 'class="action-external"' in html
    assert 'aria-label="Search papers for ACL"' in html
    assert 'aria-label="Visit the official website of ACL"' in html
    assert '"@type": "CollectionPage"' in html
    assert '"@type": "ItemList"' in html
    assert 'rel="canonical" href="http://localhost/publications?lang=en"' in html
    assert 'data-category="Others"' in html
    assert 'id="catalog-rows"' in html


def test_catalog_page_supports_chinese_and_sitemap(client_with_sample):
    response = client_with_sample.get("/publications?lang=zh")
    html = response.get_data(as_text=True)
    assert "刊物目录" in html
    assert "刊物全称" in html
    assert "刊物缩写" in html
    assert "<th>操作</th>" in html
    assert "检索论文" in html
    assert "刊物官网" in html
    assert 'aria-label="检索论文： ACL"' in html
    assert 'aria-label="访问刊物官网： ACL"' in html
    assert "检索以下刊物的论文" not in html
    assert "访问以下刊物的官方网站" not in html
    assert "人工智能" in html

    sitemap = client_with_sample.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert sitemap.mimetype == "application/xml"
    assert "/publications" in sitemap.get_data(as_text=True)


def test_repaired_homepages_use_stable_verified_official_entries():
    expected = {
        "FAST": "https://www.usenix.org/conferences",
        "ATC": "https://www.usenix.org/conferences",
        "NSDI": "https://www.usenix.org/conferences",
        "USS": "https://www.usenix.org/conferences",
        "OSDI": "https://www.usenix.org/conferences",
        "EUROCRYPT": "https://iacr.org/conferences/",
        "CRYPTO": "https://iacr.org/conferences/",
        "FSE": "https://www2.sigsoft.org/event/",
        "SOSP": "https://www.sigops.org/",
        "STOC": "https://www.sigact.org/",
        "UAI": "https://www.auai.org/",
        "ISCA": "https://iscaconf.org/",
        "HPDC": "https://hpdc.sci.utah.edu/",
        "ASE": "https://conf.researchr.org/home/ase-2026",
        "WWW": "https://thewebconf.org/",
        "CAV": "https://d30vxygbb7t252.cloudfront.net/",
        "ICME": "https://ieeeicme.org/",
        "ICASSP": "https://ieeeicassp.org/",
        "ISWC": "https://iswc2026.semanticweb.org/",
        "IGARSS": "https://www.grss-ieee.org/",
        "INFOCOM": "https://infocom2026.ieee-infocom.org/",
    }
    data = _registry()["series"]

    assert data["ECIR"]["homepage"].startswith("https://www.bcs.org/")
    for name, homepage in expected.items():
        assert data[name]["homepage"] == homepage
