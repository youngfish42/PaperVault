import json

from scripts.collect_commit_gate import main, should_commit_collection


def _decision(**overrides):
    values = {
        "progress_changed": True,
        "force_mode": False,
        "baseline_count": 100,
        "current_count": 100,
        "new_papers": 0,
    }
    values.update(overrides)
    return should_commit_collection(**values)


def test_collection_gate_preserves_net_growth_and_force_behavior():
    assert _decision(current_count=101)
    assert _decision(force_mode=True)
    assert not _decision(force_mode=True, progress_changed=False)


def test_collection_gate_commits_new_identities_when_corpus_shrinks():
    assert _decision(current_count=83, new_papers=3)


def test_collection_gate_commits_new_identities_without_net_growth():
    assert _decision(current_count=100, new_papers=3)


def test_collection_gate_skips_noop_or_missing_artifact_changes():
    assert not _decision()
    assert not _decision(new_papers=3, progress_changed=False)
    assert not _decision(current_count=101, progress_changed=False)


def test_collection_gate_cli_reads_meta_and_reports_decision(tmp_path, capsys):
    meta = tmp_path / "readme_meta.json"
    meta.write_text(json.dumps({"new_papers": 3}), encoding="utf-8")

    result = main(
        [
            "--baseline",
            "100",
            "--current",
            "83",
            "--meta",
            str(meta),
            "--progress-changed",
            "true",
        ]
    )

    captured = capsys.readouterr()
    assert result == 0
    assert captured.out.strip() == "true"
    assert "new_papers=3" in captured.err


def test_collection_gate_cli_tolerates_missing_meta(tmp_path, capsys):
    result = main(
        [
            "--baseline",
            "100",
            "--current",
            "83",
            "--meta",
            str(tmp_path / "missing.json"),
            "--progress-changed",
            "true",
        ]
    )

    assert result == 0
    assert capsys.readouterr().out.strip() == "false"
