from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from scripts import sync_hf_readme as sync


def _paper(conf: str, code: str = "#", abstract: str = "abstract") -> dict:
    return {
        "conf": conf,
        "paper_name": f"Paper in {conf}",
        "paper_abstract": abstract,
        "paper_code": code,
    }


def _write_cache(path: Path, records: list[dict]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")


def _sample_stats(tmp_path: Path) -> dict:
    cache = tmp_path / "cache.jsonl.gz"
    _write_cache(
        cache,
        [
            _paper("ACL2023", "https://github.com/example/acl"),
            _paper("ACL2023"),
            _paper("ACL2024"),
            _paper("CVPR2024", "https://github.com/example/cvpr"),
            _paper("CUSTOM2022"),
        ],
    )
    return sync._compute_stats(cache)


def test_compute_stats_aggregates_publications_in_one_scan(tmp_path):
    stats = _sample_stats(tmp_path)

    assert stats["total"] == 5
    assert stats["with_abstract"] == 5
    assert stats["with_code"] == 2
    assert stats["conf_series"] == 3

    publications = {item.name: item for item in stats["publications"]}
    acl = publications["ACL"]
    assert acl.full_name == "Annual Meeting of the Association for Computational Linguistics"
    assert acl.category_en == "Artificial Intelligence"
    assert acl.paper_count == 3
    assert acl.code_count == 1
    assert acl.years == {"2023": 2, "2024": 1}
    assert publications["CVPR"].paper_count == 1
    assert publications["CVPR"].code_count == 1
    assert publications["CUSTOM"].category_en == "Others"


def test_render_readme_includes_geo_publication_catalog(tmp_path):
    stats = _sample_stats(tmp_path)
    template = sync.HF_README_TEMPLATE.read_text(encoding="utf-8")

    rendered = sync._render_readme(template, stats)

    assert "https://papervault.top/publications" in rendered
    assert "https://papervault.top/api/v1/publications" in rendered
    assert "人工智能 · Artificial Intelligence" in rendered
    assert (
        "[Annual Meeting of the Association for Computational Linguistics]"
        "(https://aclanthology.org/venues/acl/)"
    ) in rendered
    assert "[`ACL`](https://papervault.top/#/advanced?q=SO%3DACL&run=1)" in rendered
    assert "| 3 | 1 | 2023–2024 |" in rendered
    assert "| 1 | 1 | 2024 |" in rendered
    assert "其他 · Others" in rendered
    assert "[`CUSTOM`](https://papervault.top/#/advanced?q=SO%3DCUSTOM&run=1)" in rendered
    assert rendered.count("<details>") == 2
    assert sync.PUBLICATION_CATALOG_START in rendered
    assert sync.PUBLICATION_CATALOG_END in rendered
    assert sync.RECENT_UPDATE_START in rendered
    assert "5 篇论文" in rendered
    assert rendered.startswith("---\nlicense: gpl-3.0")
    assert "task_categories:" in rendered
    assert "abstract_backfill_progress" in rendered
    assert "Dataset Viewer" in rendered
    assert "huggingface-cli download youngfish42/PaperVault" in rendered
    assert "dataset-card:" not in rendered
    assert (
        "| `cache/cache.jsonl.gz` | `papers`（默认 / default） | gzip-compressed JSON Lines (UTF-8) | 每行一篇论文 · One paper per line; one JSON object per line |\n"
        "| `cache/abstract_backfill_progress.jsonl.gz`"
    ) in rendered


def test_render_readme_requires_publication_catalog_markers(tmp_path):
    stats = _sample_stats(tmp_path)
    template = sync.HF_README_TEMPLATE.read_text(encoding="utf-8")
    template = template.replace(sync.PUBLICATION_CATALOG_END, "")

    with pytest.raises(RuntimeError, match="hf-publication-catalog-end"):
        sync._render_readme(template, stats)


def test_table_text_escapes_pipes_and_line_breaks():
    assert sync._table_text("first|second\nthird") == "first\\|second third"
