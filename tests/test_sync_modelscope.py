from __future__ import annotations

import gzip
import hashlib
import json
import logging
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from scripts import sync_hf_readme as hf
from scripts import sync_modelscope as sync

EXPECTED_MODELSCOPE_TASKS = [
    "text-classification",
    "text-generation",
    "feature-extraction",
    "sentence-similarity",
    "fill-mask",
]


def _write_snapshot(root: Path) -> None:
    (root / "cache").mkdir(parents=True, exist_ok=True)
    (root / sync.README_PATH).write_text(
        hf.HF_README_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8"
    )
    with gzip.open(root / sync.CACHE_PATH, "wt", encoding="utf-8") as handle:
        handle.write(json.dumps({"paper_name": "one"}) + "\n")
        handle.write(json.dumps({"paper_name": "two"}) + "\n")
    (root / sync.GITATTRIBUTES_PATH).write_text("*.gz filter=lfs\n", encoding="utf-8")
    (root / sync.LOADER_PATH).write_text(sync.MODELSCOPE_LOADER, encoding="utf-8")
    for relative_path in sync.CHART_PATHS:
        path = root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"<svg>{relative_path}</svg>\n", encoding="utf-8")

    for relative_path in (
        "cache/abstract_backfill_progress.jsonl.gz",
        "cache/pwc_backfill_progress.jsonl.gz",
        "cache/wayback_repair_checkpoint.json",
        "pics/other/chart.svg",
    ):
        path = root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("exclude me", encoding="utf-8")


def _modelscope_metadata(rendered: str) -> dict:
    parts = rendered.split("---", 2)
    assert parts[0] == ""
    return yaml.safe_load(parts[1])


def _local_file(tmp_path: Path, relative: str, content: bytes) -> sync.LocalFile:
    path = tmp_path / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return sync.LocalFile(relative, path, len(content), sync._sha256(path))


def _remote(local: sync.LocalFile, **overrides) -> SimpleNamespace:
    values = {
        "path": local.path,
        "size": local.size,
        "sha256": local.sha256,
        "lfs": None,
        "is_dir": False,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_download_uses_pinned_revision_and_exact_allowlist(tmp_path, monkeypatch):
    calls = {}

    class FakeHfApi:
        def __init__(self, token=None):
            calls["token"] = token

        def dataset_info(self, **kwargs):
            calls["dataset_info"] = kwargs
            return SimpleNamespace(sha="fixed-commit-sha")

    def fake_snapshot_download(**kwargs):
        calls["snapshot_download"] = kwargs
        return str(tmp_path / "snapshot")

    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub",
        SimpleNamespace(HfApi=FakeHfApi, snapshot_download=fake_snapshot_download),
    )

    revision = sync.download_hf_snapshot(
        source_repo="youngfish42/PaperVault",
        token="hf-secret",
        snapshot_dir=tmp_path / "snapshot",
    )

    assert revision == "fixed-commit-sha"
    assert calls["token"] == "hf-secret"
    assert calls["dataset_info"] == {
        "repo_id": "youngfish42/PaperVault",
        "revision": "main",
    }
    snapshot = calls["snapshot_download"]
    assert snapshot["revision"] == "fixed-commit-sha"
    assert snapshot["allow_patterns"] == list(sync.MIRROR_PATHS)
    assert set(snapshot["allow_patterns"]) == {
        "README.md",
        "cache/cache.jsonl.gz",
        ".gitattributes",
        *sync.CHART_PATHS,
        sync.LOADER_PATH,
    }
    assert not any("progress" in path for path in snapshot["allow_patterns"])


def test_collect_local_files_includes_readme_cache_config_and_charts(tmp_path):
    _write_snapshot(tmp_path)

    files, rows = sync.collect_local_files(tmp_path)

    assert rows == 2
    assert [item.path for item in files] == list(sync.MIRROR_PATHS)
    assert all(item.size > 0 and len(item.sha256) == 64 for item in files)


def test_collect_local_files_allows_missing_gitattributes(tmp_path):
    _write_snapshot(tmp_path)
    (tmp_path / sync.GITATTRIBUTES_PATH).unlink()

    files, _ = sync.collect_local_files(tmp_path)

    assert [item.path for item in files] == list(sync.REQUIRED_PATHS)


@pytest.mark.parametrize("relative_path", sync.CHART_PATHS)
def test_collect_local_files_requires_every_readme_chart(tmp_path, relative_path):
    _write_snapshot(tmp_path)
    (tmp_path / relative_path).unlink()

    with pytest.raises(RuntimeError, match="required HF file is missing"):
        sync.collect_local_files(tmp_path)


def test_render_modelscope_readme_uses_platform_specific_content():
    rendered = sync.render_modelscope_readme(
        hf.HF_README_TEMPLATE.read_text(encoding="utf-8")
    )

    assert rendered.split("---", 2)[2].lstrip().startswith("# PaperVault Dataset")
    metadata = _modelscope_metadata(rendered)
    assert metadata["license"] == "GPL-3.0"
    assert set(metadata["text"]) == set(EXPECTED_MODELSCOPE_TASKS)
    assert all(task["languages"] == ["en"] for task in metadata["text"].values())
    assert metadata["configs"] == [
        {
            "config_name": "papers",
            "data_files": [{"split": "train", "path": "cache/cache.jsonl.gz"}],
        }
    ]
    assert "task_categories:" not in rendered
    assert "tasks" not in metadata
    assert "abstract_backfill_progress" not in rendered
    assert "Dataset Viewer 与" not in rendered
    assert "datasets.load_dataset" not in rendered
    assert "ms-hub download youngfish42/PaperVault cache/cache.jsonl.gz" in rendered
    assert "from modelscope_hub import HubApi" in rendered
    assert "Hugging Face 是权威数据源" in rendered
    assert "收录刊物清单 · Publication Catalog" in rendered
    assert "dataset-card:hf-" not in rendered


def test_render_modelscope_gitattributes_predeclares_lfs_paths_idempotently():
    source = '*.gz filter=lfs diff=lfs merge=lfs -text\n# existing comment\n'

    rendered = sync.render_modelscope_gitattributes(source)

    assert rendered.startswith(source)
    for relative_path in sync.LFS_PATHS:
        assert rendered.count(f'"/{relative_path}" {sync.LFS_ATTRIBUTES}') == 1
    assert sync.render_modelscope_gitattributes(rendered) == rendered


def test_modelscope_loader_is_nonempty_valid_python():
    assert sync.MODELSCOPE_LOADER.strip()
    compile(sync.MODELSCOPE_LOADER, sync.LOADER_PATH, "exec")


def test_render_modelscope_readme_accepts_legacy_hf_card():
    legacy = """---
license: gpl-3.0
---
# PaperVault Dataset

| 路径 Path | 子集 Subset |
|---|---|
| `cache/cache.jsonl.gz` | `papers` |
| `cache/abstract_backfill_progress.jsonl.gz` | `abstract_backfill_progress` |

Hugging Face 会自动为 `cache.jsonl.gz` 生成 Parquet 视图。

> 💡 Dataset Viewer 与 `datasets.load_dataset(...)`。

### 📐 字段 Schema

## ⬇️ 获取方式 · How to download

旧版 HF 下载说明。

## 🔁 更新节奏 · Update cadence

旧版更新说明。

## 🌐 线上服务 · Live Service
"""

    rendered = sync.render_modelscope_readme(legacy)

    assert rendered.split("---", 2)[2].lstrip().startswith("# PaperVault Dataset")
    assert _modelscope_metadata(rendered)["license"] == "GPL-3.0"
    assert "abstract_backfill_progress" not in rendered
    assert "datasets.load_dataset" not in rendered
    assert "旧版 HF 下载说明" not in rendered
    assert "旧版更新说明" not in rendered
    assert "ms-hub download" in rendered
    assert "Hugging Face 是权威数据源" in rendered


@pytest.mark.parametrize("relative_path", [sync.README_PATH, sync.CACHE_PATH])
def test_collect_local_files_requires_readme_and_cache(tmp_path, relative_path):
    _write_snapshot(tmp_path)
    (tmp_path / relative_path).unlink()

    with pytest.raises(RuntimeError, match="required HF file is missing"):
        sync.collect_local_files(tmp_path)


def test_collect_local_files_rejects_empty_readme(tmp_path):
    _write_snapshot(tmp_path)
    (tmp_path / sync.README_PATH).write_text(" \n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="README.md"):
        sync.collect_local_files(tmp_path)


def test_collect_local_files_rejects_non_gzip_cache(tmp_path):
    _write_snapshot(tmp_path)
    (tmp_path / sync.CACHE_PATH).write_bytes(b"not gzip")

    with pytest.raises(RuntimeError, match="not gzip"):
        sync.collect_local_files(tmp_path)


def test_collect_local_files_rejects_invalid_jsonl(tmp_path):
    _write_snapshot(tmp_path)
    with gzip.open(tmp_path / sync.CACHE_PATH, "wt", encoding="utf-8") as handle:
        handle.write("not-json\n")

    with pytest.raises(RuntimeError, match="invalid JSONL"):
        sync.collect_local_files(tmp_path)


def test_changed_files_requires_hash_for_same_size_content(tmp_path):
    same = _local_file(tmp_path, "README.md", b"same")
    missing = _local_file(tmp_path, "missing.svg", b"missing")
    resized = _local_file(tmp_path, "resized.svg", b"resized")
    digest_changed = _local_file(tmp_path, "digest.svg", b"digest")
    unknown_hash = _local_file(tmp_path, "unknown.svg", b"unknown")
    files = [same, missing, resized, digest_changed, unknown_hash]
    remote = {
        same.path: _remote(same),
        resized.path: _remote(resized, size=resized.size + 1),
        digest_changed.path: _remote(digest_changed, sha256="0" * 64),
        unknown_hash.path: _remote(unknown_hash, sha256=None),
    }

    changed = sync.changed_files(files, remote)

    assert [item.path for item in changed] == [
        "missing.svg",
        "resized.svg",
        "digest.svg",
        "unknown.svg",
    ]


def test_stage_files_preserves_relative_paths(tmp_path):
    files = [
        _local_file(tmp_path / "source", "README.md", b"readme"),
        _local_file(tmp_path / "source", sync.CHART_PATHS[0], b"chart"),
    ]

    staged = sync.stage_files(files, tmp_path / "staging")

    assert [item.path for item in staged] == ["README.md", sync.CHART_PATHS[0]]
    assert (tmp_path / "staging" / "README.md").read_bytes() == b"readme"
    assert (tmp_path / "staging" / sync.CHART_PATHS[0]).read_bytes() == b"chart"


def test_verify_remote_files_reports_missing_size_and_hash_errors(tmp_path):
    local = _local_file(tmp_path, "README.md", b"readme")

    assert "missing" in sync.verify_remote_files([local], {})[0]
    assert "size mismatch" in sync.verify_remote_files(
        [local], {local.path: _remote(local, size=1)}
    )[0]
    assert "SHA-256 mismatch" in sync.verify_remote_files(
        [local], {local.path: _remote(local, sha256="0" * 64)}
    )[0]
    assert "SHA-256 unavailable" in sync.verify_remote_files(
        [local], {local.path: _remote(local, sha256=None)}
    )[0]
    assert sync.verify_remote_files([local], {local.path: _remote(local)}) == []


def test_safe_exception_message_redacts_urls_and_credentials():
    message = sync.safe_exception_message(
        RuntimeError(
            "PUT https://upload.example/blob?X-Amz-Signature=secret-signature&"
            "X-Amz-Credential=temp-credential failed; "
            "request /commit/master?access_token=url-token; "
            "Authorization: Bearer bearer-secret; api_key=key-secret"
        )
    )

    assert "secret-signature" not in message
    assert "temp-credential" not in message
    assert "url-token" not in message
    assert "bearer-secret" not in message
    assert "key-secret" not in message
    assert "https://upload.example/blob?<redacted>" in message
    assert "/commit/master?<redacted>" in message


class FakeModelScopeApi:
    def __init__(
        self,
        remote=None,
        *,
        apply_uploads=True,
        auto_track_lfs=False,
        fail_auth=False,
        fail_upload=False,
    ):
        self.remote = remote or {}
        self.apply_uploads = apply_uploads
        self.auto_track_lfs = auto_track_lfs
        self.fail_auth = fail_auth
        self.fail_upload = fail_upload
        self.uploads = []
        self.repo_reads = []

    def whoami(self):
        if self.fail_auth:
            raise RuntimeError("invalid token")
        return SimpleNamespace(username="youngfish42")

    def get_repo(self, **kwargs):
        if self.fail_auth:
            raise RuntimeError("invalid token")
        self.repo_reads.append(kwargs)
        return SimpleNamespace(repo_id=sync.DEFAULT_TARGET_REPO)

    def list_repo_files(self, **kwargs):
        return list(self.remote.values())

    def upload_folder(self, **kwargs):
        self.uploads.append(kwargs)
        if self.fail_upload:
            raise RuntimeError("upload failed: https://upload.example/blob?X-Amz-Signature=secret-signature")
        if not self.apply_uploads:
            return
        for path in Path(kwargs["folder_path"]).rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(kwargs["folder_path"]).as_posix()
            local = sync.LocalFile(
                relative,
                path,
                path.stat().st_size,
                sync._sha256(path),
            )
            self.remote[relative] = _remote(local)
        if self.auto_track_lfs:
            attributes_path = Path(kwargs["folder_path"]) / sync.GITATTRIBUTES_PATH
            raw_attributes = attributes_path.read_bytes()
            newline = "\r\n" if b"\r\n" in raw_attributes else "\n"
            lines = raw_attributes.decode("utf-8").splitlines()
            for path in Path(kwargs["folder_path"]).rglob("*.svg"):
                relative = path.relative_to(kwargs["folder_path"]).as_posix()
                rule = f'"/{relative}" {sync.LFS_ATTRIBUTES}'
                if rule not in lines:
                    lines.append(rule)
            content = (newline.join(lines) + newline).encode("utf-8")
            self.remote[sync.GITATTRIBUTES_PATH] = SimpleNamespace(
                path=sync.GITATTRIBUTES_PATH,
                size=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
                lfs=None,
                is_dir=False,
            )


def _install_fake_modelscope(monkeypatch, api):
    monkeypatch.setitem(
        sys.modules,
        "modelscope_hub",
        SimpleNamespace(HubApi=lambda token: api),
    )


def _mock_hf_download(monkeypatch, source: Path | None = None):
    def fake_download(*, source_repo, token, snapshot_dir):
        if source is None:
            _write_snapshot(snapshot_dir)
        else:
            shutil.copytree(source, snapshot_dir, dirs_exist_ok=True)
        return "fixed-commit-sha"

    monkeypatch.setattr(sync, "download_hf_snapshot", fake_download)


def _set_main_env(monkeypatch):
    monkeypatch.setenv("MODELSCOPE_API_TOKEN", "ms-secret")
    monkeypatch.setenv("PAPERVAULT_HF_REPO_ID", "youngfish42/PaperVault")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("MODELSCOPE_SYNC_RUN_URL", raising=False)


def test_main_uploads_changes_and_verifies_remote(tmp_path, monkeypatch, capsys):
    api = FakeModelScopeApi()
    _install_fake_modelscope(monkeypatch, api)
    _mock_hf_download(monkeypatch)
    _set_main_env(monkeypatch)

    result = sync.main(["--work-dir", str(tmp_path)])

    assert result == 0
    assert len(api.uploads) == 1
    upload = api.uploads[0]
    assert upload["revision"] == "master"
    assert upload["sync_remote_repo"] is False
    assert "fixed-commit-sha" in upload["commit_message"]
    assert set(api.remote) == set(sync.MIRROR_PATHS)
    assert "upload and remote verification completed" in capsys.readouterr().out
    assert logging.getLogger("modelscope_hub").level == logging.CRITICAL
    staged_readme = (tmp_path / "staging" / "README.md").read_text(encoding="utf-8")
    assert "task_categories:" not in staged_readme
    assert set(_modelscope_metadata(staged_readme)["text"]) == set(EXPECTED_MODELSCOPE_TASKS)
    assert _modelscope_metadata(staged_readme)["license"] == "GPL-3.0"
    assert "ms-hub download" in staged_readme
    assert (tmp_path / "staging" / sync.LOADER_PATH).read_text(encoding="utf-8") == sync.MODELSCOPE_LOADER


def test_main_predeclares_lfs_rules_for_modelscope(tmp_path, monkeypatch, capsys):
    api = FakeModelScopeApi(auto_track_lfs=True)
    _install_fake_modelscope(monkeypatch, api)
    _mock_hf_download(monkeypatch)
    _set_main_env(monkeypatch)

    first_result = sync.main(["--work-dir", str(tmp_path)])
    second_result = sync.main(["--work-dir", str(tmp_path)])

    assert first_result == 0
    assert second_result == 0
    assert len(api.uploads) == 1
    assert "no upload needed" in capsys.readouterr().out
    attributes = (tmp_path / "snapshot" / sync.GITATTRIBUTES_PATH).read_text(
        encoding="utf-8"
    )
    for relative_path in sync.LFS_PATHS:
        assert f'"/{relative_path}" {sync.LFS_ATTRIBUTES}' in attributes


def test_main_write_only_token_does_not_require_whoami(tmp_path, monkeypatch):
    api = FakeModelScopeApi()
    _install_fake_modelscope(monkeypatch, api)
    _mock_hf_download(monkeypatch)
    _set_main_env(monkeypatch)

    def unexpected_whoami():
        raise AssertionError("write-only sync must not call whoami")

    api.whoami = unexpected_whoami

    result = sync.main(["--work-dir", str(tmp_path)])

    assert result == 0
    assert len(api.uploads) == 1


def test_main_dry_run_never_uploads(tmp_path, monkeypatch, capsys):
    api = FakeModelScopeApi()
    _install_fake_modelscope(monkeypatch, api)
    _mock_hf_download(monkeypatch)
    _set_main_env(monkeypatch)

    result = sync.main(["--work-dir", str(tmp_path), "--dry-run"])

    assert result == 0
    assert api.uploads == []
    assert api.remote == {}
    assert "no ModelScope write performed" in capsys.readouterr().out


def test_main_noop_does_not_create_empty_commit(tmp_path, monkeypatch, capsys):
    source = tmp_path / "source"
    _write_snapshot(source)
    expected = tmp_path / "expected"
    shutil.copytree(source, expected)
    readme_path = expected / "README.md"
    readme_path.write_text(
        sync.render_modelscope_readme(readme_path.read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    gitattributes_path = expected / sync.GITATTRIBUTES_PATH
    gitattributes_path.write_text(
        sync.render_modelscope_gitattributes(
            gitattributes_path.read_text(encoding="utf-8")
        ),
        encoding="utf-8",
    )
    local_files, _ = sync.collect_local_files(expected)
    api = FakeModelScopeApi({item.path: _remote(item) for item in local_files})
    _install_fake_modelscope(monkeypatch, api)
    _mock_hf_download(monkeypatch, source)
    _set_main_env(monkeypatch)

    result = sync.main(["--work-dir", str(tmp_path / "work")])

    assert result == 0
    assert api.uploads == []
    assert "no upload needed" in capsys.readouterr().out


def test_main_fails_when_remote_verification_does_not_match(tmp_path, monkeypatch, capsys):
    api = FakeModelScopeApi(apply_uploads=False)
    _install_fake_modelscope(monkeypatch, api)
    _mock_hf_download(monkeypatch)
    _set_main_env(monkeypatch)

    result = sync.main(["--work-dir", str(tmp_path)])

    assert result == 1
    assert len(api.uploads) == 1
    assert "verification failed" in capsys.readouterr().err


def test_main_requires_token_before_download(monkeypatch, capsys):
    monkeypatch.delenv("MODELSCOPE_API_TOKEN", raising=False)
    monkeypatch.setenv("PAPERVAULT_HF_REPO_ID", "youngfish42/PaperVault")

    result = sync.main([])

    assert result == 1
    assert "MODELSCOPE_API_TOKEN is required" in capsys.readouterr().err


def test_main_target_access_failure_happens_before_download(tmp_path, monkeypatch, capsys):
    api = FakeModelScopeApi(fail_auth=True)
    _install_fake_modelscope(monkeypatch, api)
    _set_main_env(monkeypatch)

    def unexpected_download(**kwargs):
        raise AssertionError("HF download must not run after auth failure")

    monkeypatch.setattr(sync, "download_hf_snapshot", unexpected_download)

    result = sync.main(["--work-dir", str(tmp_path)])

    assert result == 1
    assert "invalid token" in capsys.readouterr().err


def test_main_upload_failure_returns_nonzero(tmp_path, monkeypatch, capsys):
    api = FakeModelScopeApi(fail_upload=True)
    _install_fake_modelscope(monkeypatch, api)
    _mock_hf_download(monkeypatch)
    _set_main_env(monkeypatch)

    result = sync.main(["--work-dir", str(tmp_path)])

    assert result == 1
    error_output = capsys.readouterr().err
    assert "upload failed" in error_output
    assert "secret-signature" not in error_output
    assert "?<redacted>" in error_output
