"""Regression tests for the README recent-update meta snapshot."""

from maintain import _recent_update_meta, build_recent_publications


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
    assert meta["recent_publications"][1]["paper_count"] == 102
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


def test_recent_publications_render_bilingual_tables_and_search_links():
    meta = {
        "recent_publications": [
            {"conf": "MICCAI2025", "updated_at": "2026-12-08", "paper_count": 1860}
        ]
    }

    zh = build_recent_publications(meta, "zh")
    en = build_recent_publications(meta, "en")

    assert "| 刊物 | 最近更新 | 累计收录 |" in zh
    assert "1,860 篇" in zh
    assert "| Publication | Last updated | Papers indexed |" in en
    assert "https://papervault.top/#/advanced?q=SO%3DMICCAI2025&run=1" in en


def test_recent_publications_empty_state_is_explicit():
    assert "下次采集到新增论文后" in build_recent_publications({}, "zh")
    assert "after new papers are collected" in build_recent_publications({}, "en")
