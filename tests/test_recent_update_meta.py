"""Regression tests for the README recent-update meta snapshot."""

import json
from pathlib import Path

import maintain
from maintain import (
    _recent_update_meta,
    build_publication_search_query,
    build_recent_publications,
)


def _papers(prefix, n):
    return [{"paper_url": f"https://example.org/{prefix}/{i}"} for i in range(n)]


def test_meta_records_new_identities_not_totals():
    before = {"NIPS2024": _papers("nips", 100), "ICML2024": _papers("icml", 50)}
    after = {**before, "ICLR2025": _papers("iclr", 12)}
    meta = _recent_update_meta(before, after)
    assert meta["new_papers"] == 12
    assert meta["new_conferences"] == 1


def test_meta_force_rebuild_against_existing_cache_is_zero():
    # A force rebuild of an unchanged corpus must report zero new papers,
    # never the whole-corpus total.
    cache = {"NIPS2024": _papers("nips", 100), "ICML2024": _papers("icml", 50)}
    meta = _recent_update_meta(cache, {k: list(v) for k, v in cache.items()})
    assert meta["new_papers"] == 0
    assert meta["new_conferences"] == 0


def test_meta_empty_bootstrap_counts_everything():
    after = {"NIPS2024": _papers("nips", 100)}
    meta = _recent_update_meta({}, after)
    assert meta["new_papers"] == 100
    assert meta["new_conferences"] == 1


def test_meta_shrinking_corpus_never_goes_negative():
    # A full rebuild that legitimately shrinks the corpus (dropped conf,
    # fewer records) must not produce a negative "new papers" count.
    before = {"NIPS2024": _papers("nips", 100), "ICML2024": _papers("icml", 50)}
    after = {"NIPS2024": _papers("nips", 80)}
    meta = _recent_update_meta(before, after)
    assert meta["new_papers"] == 0
    assert meta["new_conferences"] == 0


def test_meta_counts_only_genuinely_new_records_on_shrink():
    before = {"NIPS2024": _papers("nips", 100)}
    after = {"NIPS2024": _papers("nips", 80) + _papers("nips-new", 3)}
    meta = _recent_update_meta(before, after)
    assert meta["new_papers"] == 3
    assert meta["new_conferences"] == 0


def test_meta_falls_back_to_title_when_url_missing():
    before = {"NIPS2024": [{"paper_name": "Paper A"}]}
    after = {"NIPS2024": [{"paper_name": "Paper A"}, {"paper_name": "Paper B"}]}
    meta = _recent_update_meta(before, after)
    assert meta["new_papers"] == 1


def test_meta_tracks_and_reorders_recent_publications():
    before = {
        "NIPS2024": _papers("nips", 100),
        "ICML2024": _papers("icml", 50),
    }
    after = {
        "NIPS2024": before["NIPS2024"] + _papers("nips-new", 2),
        "ICML2024": before["ICML2024"],
        "ICLR2025": _papers("iclr", 12),
    }
    previous = {
        "recent_publications": [
            {"conf": "NIPS2024", "updated_at": "2026-01-01", "paper_count": 100},
            {"conf": "ICML2024", "updated_at": "2025-12-01", "paper_count": 50},
        ]
    }

    meta = _recent_update_meta(before, after, previous)

    assert meta["new_papers"] == 14
    assert [entry["conf"] for entry in meta["recent_publications"]] == [
        "ICLR2025",
        "NIPS2024",
        "ICML2024",
    ]
    assert meta["recent_publications"][0]["paper_count"] == 12
    assert meta["recent_publications"][0]["new_papers"] == 12
    assert meta["recent_publications"][1]["paper_count"] == 102
    assert meta["recent_publications"][1]["new_papers"] == 2
    assert meta["recent_publications"][1]["updated_at"] == meta["last_update"]
    assert meta["recent_publications"][2]["updated_at"] == "2025-12-01"


def test_meta_retains_only_five_recent_publications():
    after = {f"CONF{year}": _papers(str(year), 1) for year in range(2020, 2027)}

    meta = _recent_update_meta({}, after)

    assert len(meta["recent_publications"]) == 5
    assert sum(entry["paper_count"] for entry in meta["recent_publications"]) == 5


def test_meta_preserves_history_when_no_new_papers_arrive():
    cache = {"NIPS2024": _papers("nips", 100)}
    previous = {
        "recent_publications": [
            {"conf": "NIPS2024", "updated_at": "2026-01-01", "paper_count": 99}
        ]
    }

    meta = _recent_update_meta(cache, cache, previous)

    assert meta["new_papers"] == 0
    assert meta["recent_publications"] == [
        {
            "conf": "NIPS2024",
            "updated_at": "2026-01-01",
            "paper_count": 100,
        }
    ]


def test_publication_search_query_splits_series_from_trailing_year():
    assert build_publication_search_query("MICCAI2025") == "SO=MICCAI AND PY=2025"
    assert build_publication_search_query("ACL 2024") == "SO=ACL AND PY=2024"
    assert build_publication_search_query("Workshop W00 2000") == (
        'SO="Workshop W00" AND PY=2000'
    )
    assert build_publication_search_query("JMLR") == "SO=JMLR"


def test_recent_publications_render_bilingual_tables_and_search_links():
    meta = {
        "recent_publications": [
            {
                "conf": "MICCAI2025",
                "updated_at": "2026-12-08",
                "new_papers": 28,
                "paper_count": 1860,
            }
        ]
    }

    zh = build_recent_publications(meta, "zh")
    en = build_recent_publications(meta, "en")

    assert "| 刊物 | 分类 | 最近更新 | 最近新增 | 累计收录 |" in zh
    assert "计算机图形学与多媒体" in zh
    assert "28 篇" in zh
    assert "1,860 篇" in zh
    assert "| Publication | Category | Last updated | Recently added | Papers indexed |" in en
    assert "Computer Graphics & Multimedia" in en
    assert (
        "https://papervault.top/#/advanced?"
        "q=SO%3DMICCAI%20AND%20PY%3D2025&run=1"
    ) in en


def test_recent_publications_empty_state_is_explicit():
    assert "下次采集到新增论文后" in build_recent_publications({}, "zh")
    assert "after new papers are collected" in build_recent_publications({}, "en")


def test_recent_publications_marks_legacy_missing_new_count():
    meta = {
        "recent_publications": [
            {"conf": "MICCAI2025", "updated_at": "2026-12-08", "paper_count": 1860}
        ]
    }

    rendered = build_recent_publications(meta, "zh")

    assert "| 2026-12-08 | — | 1,860 篇 |" in rendered


def test_update_single_readme_replaces_publications_idempotently(tmp_path, monkeypatch):
    path = tmp_path / "README.md"
    path.write_text(
        "<!-- recent-update-start -->\nold brief\n<!-- recent-update-end -->\n"
        "<!-- recent-publications-start -->\nold publications\n"
        "<!-- recent-publications-end -->\n"
        "<!-- stats-start -->\nold stats\n<!-- stats-end -->\n"
        "<!-- confs-list-start -->\nold confs\n<!-- confs-list-end -->\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(maintain, "build_hierarchical_confs_list", lambda: "CONFS")
    monkeypatch.setattr(maintain, "build_stats_section", lambda stats: "STATS")
    stats = {
        "total_papers": 1860,
        "total_series": 1,
        "total_abstracts": 1800,
        "total_code": 100,
    }
    meta = {
        "recent_publications": [
            {
                "conf": "MICCAI2025",
                "updated_at": "2026-12-08",
                "new_papers": 28,
                "paper_count": 1860,
            }
        ]
    }

    maintain._update_single_readme(str(path), "zh", stats, meta)
    first = path.read_text(encoding="utf-8")
    maintain._update_single_readme(str(path), "zh", stats, meta)

    assert path.read_text(encoding="utf-8") == first
    assert "old publications" not in first
    assert "q=SO%3DMICCAI%20AND%20PY%3D2025&run=1" in first
    assert "| 计算机图形学与多媒体 | 2026-12-08 | 28 篇 | 1,860 篇 |" in first


def test_seeded_recent_publications_are_complete_and_have_new_paper_evidence():
    root = Path(__file__).resolve().parents[1]
    meta = json.loads((root / "cache" / "readme_meta.json").read_text(encoding="utf-8"))
    entries = meta["recent_publications"]

    assert len(entries) == 5
    assert len({entry["conf"] for entry in entries}) == 5
    assert all(entry["new_papers"] > 0 for entry in entries)
    assert all(entry["paper_count"] >= entry["new_papers"] for entry in entries)
    dates = [entry["updated_at"] for entry in entries]
    assert dates == sorted(dates, reverse=True)


def test_readme_recent_publication_headings_and_columns():
    root = Path(__file__).resolve().parents[1]
    zh = (root / "README.md").read_text(encoding="utf-8")
    en = (root / "README.en.md").read_text(encoding="utf-8")

    assert "## :new: 最近更新刊物" in zh
    assert "最近更新的 5 个刊物" not in zh
    assert "| 刊物 | 分类 | 最近更新 | 最近新增 | 累计收录 |" in zh
    assert "## :new: Recently Updated Publications" in en
    assert "5 Most Recently Updated Publications" not in en
    assert "| Publication | Category | Last updated | Recently added | Papers indexed |" in en
