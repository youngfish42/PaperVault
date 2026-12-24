"""Mirror PaperVault artifacts and a ModelScope-specific dataset card."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

CACHE_PATH = "cache/cache.jsonl.gz"
README_PATH = "README.md"
LOADER_PATH = "PaperVault.py"
GITATTRIBUTES_PATH = ".gitattributes"
CHART_PATHS = (
    "pics/stats/stats_overview.svg",
    "pics/stats/papers_by_category.svg",
    "pics/stats/papers_by_year.svg",
    "pics/stats/wordcloud.svg",
)
REQUIRED_PATHS = (README_PATH, CACHE_PATH, *CHART_PATHS, LOADER_PATH)
OPTIONAL_PATHS = (GITATTRIBUTES_PATH,)
MIRROR_PATHS = (*REQUIRED_PATHS, *OPTIONAL_PATHS)
LFS_PATHS = (CACHE_PATH, *CHART_PATHS)
LFS_ATTRIBUTES = "filter=lfs diff=lfs merge=lfs -text"
DEFAULT_TARGET_REPO = "youngfish42/PaperVault"


@dataclass(frozen=True)
class LocalFile:
    path: str
    local_path: Path
    size: int
    sha256: str


MODELSCOPE_FRONTMATTER = """---
license: GPL-3.0
pretty_name: PaperVault
size_categories:
  - 100K<n<1M
tags:
  - papers
  - academic
  - bibliography
  - nlp
  - computer-vision
  - machine-learning
text:
  text-classification:
    languages:
      - en
  text-generation:
    languages:
      - en
  feature-extraction:
    languages:
      - en
  sentence-similarity:
    languages:
      - en
  fill-mask:
    languages:
      - en
configs:
  - config_name: papers
    data_files:
      - split: train
        path: "cache/cache.jsonl.gz"
---

"""

MODELSCOPE_LOADER = '''"""Stream records from the PaperVault JSONL.gz main cache."""

import gzip
import json
from pathlib import Path


def iter_papers(cache_path):
    """Yield one paper metadata object per JSONL record."""
    path = Path(cache_path)
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)
'''

MODELSCOPE_VIEWER_NOTE = """ModelScope 镜像发布论文主缓存、README、仓库配置与统计图；摘要/PWC 进度和 Wayback 检查点不属于公开镜像内容。Hugging Face 权威源另提供 Dataset Viewer、Parquet 视图及摘要回填进度。The ModelScope mirror publishes the main paper cache, README, repository configuration and charts. Abstract/PWC progress ledgers and Wayback checkpoints are not mirrored; the authoritative Hugging Face dataset additionally provides its Dataset Viewer, Parquet view and abstract-backfill progress."""

MODELSCOPE_DOWNLOAD = """## ⬇️ 获取方式 · How to download

ModelScope 镜像中的 `cache/cache.jsonl.gz` 与 Hugging Face 权威源的主缓存一致，无需克隆 GitHub 仓库。The main cache in this ModelScope mirror is identical to the authoritative Hugging Face artifact; no GitHub clone is required.

#### 方式 A · Option A — `ms-hub`（推荐 / recommended）

```bash
pip install modelscope-hub

ms-hub download youngfish42/PaperVault cache/cache.jsonl.gz \
    --repo-type dataset --local-dir ./data
```

#### 方式 B · Option B — `modelscope_hub` Python SDK

```python
from modelscope_hub import HubApi
import gzip, json

api = HubApi()
path = api.download_file(
    repo_id="youngfish42/PaperVault",
    repo_type="dataset",
    file_path="cache/cache.jsonl.gz",
    revision="master",
)

with gzip.open(path, "rt", encoding="utf-8") as f:
    for line in f:
        record = json.loads(line)
        # 在这里处理一条记录 · do something with the record
```

#### 方式 C · Option C — 数据集同名加载器 · `PaperVault.py`

镜像同时提供非空的 `PaperVault.py`，可直接流式读取主缓存。The repository also includes the non-empty `PaperVault.py` loader for streaming the main cache.

```python
from PaperVault import iter_papers

for paper in iter_papers("data/cache/cache.jsonl.gz"):
    print(paper["paper_name"])
```

#### 其他渠道 · Other channels

需要 Hugging Face Dataset Viewer、自动 Parquet 视图或摘要回填进度时，请访问 [Hugging Face 权威数据集](https://huggingface.co/datasets/youngfish42/PaperVault)。For the Hugging Face Dataset Viewer, auto-generated Parquet view or abstract-backfill progress, visit the [authoritative Hugging Face dataset](https://huggingface.co/datasets/youngfish42/PaperVault).

> 💡 文件压缩后约 120 MB（会随数据持续增长），解压后是 GB 级 JSONL 流，请按行流式读取，不要整体载入内存。The file is ~120 MB compressed (and growing) and decompresses to a multi-GB JSONL stream. Stream it line-by-line rather than loading the whole thing into memory."""

MODELSCOPE_CADENCE = """## 🔁 更新节奏 · Update cadence

Hugging Face 是权威数据源，ModelScope 是每日发布镜像。镜像工作流从固定 HF 提交获取 README、主缓存、可选仓库配置和四张统计图，按大小与 SHA-256 跳过未变化文件并验证上传结果，也支持手动 dry-run。Hugging Face is the authoritative source, while ModelScope is the daily publication mirror. The workflow downloads the README, main cache, optional repository configuration and four charts from a pinned HF revision, skips unchanged files using size and SHA-256, verifies uploads, and supports manual dry runs.

每日镜像 · Daily mirror: **[modelscope.cn/datasets/youngfish42/PaperVault](https://www.modelscope.cn/datasets/youngfish42/PaperVault)**"""


def _strip_dataset_frontmatter(content: str) -> str:
    if not content.startswith("---\n"):
        raise RuntimeError("HF README is missing YAML front matter")
    end = content.find("\n---\n", 4)
    if end == -1:
        raise RuntimeError("HF README has unterminated YAML front matter")
    return content[end + 5 :]


def _replace_section(content: str, *, start: str, end: str, replacement: str) -> str:
    start_idx = content.find(start)
    end_idx = content.find(end, start_idx + len(start)) if start_idx != -1 else -1
    if start_idx == -1 or end_idx == -1:
        raise RuntimeError(f"HF README section not found: {start} -> {end}")
    return content[:start_idx] + replacement + content[end_idx:]


def render_modelscope_readme(content: str) -> str:
    content = _strip_dataset_frontmatter(content)
    content = "\n".join(
        line
        for line in content.splitlines()
        if not line.startswith("| `cache/abstract_backfill_progress.jsonl.gz`")
    )
    content = _replace_section(
        content,
        start="Hugging Face 会自动为",
        end="### 📐 字段 Schema",
        replacement=MODELSCOPE_VIEWER_NOTE + "\n\n",
    )
    content = _replace_section(
        content,
        start="## ⬇️ 获取方式 · How to download",
        end="## 🔁 更新节奏 · Update cadence",
        replacement=MODELSCOPE_DOWNLOAD + "\n\n---\n\n",
    )
    content = _replace_section(
        content,
        start="## 🔁 更新节奏 · Update cadence",
        end="## 🌐 线上服务 · Live Service",
        replacement=MODELSCOPE_CADENCE + "\n\n---\n\n",
    )
    return MODELSCOPE_FRONTMATTER + content.lstrip()


def render_modelscope_gitattributes(content: str) -> str:
    lines = content.splitlines()
    for relative_path in LFS_PATHS:
        rule = f'"/{relative_path}" {LFS_ATTRIBUTES}'
        if rule not in lines:
            lines.append(rule)
    return "\n".join(lines) + "\n"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_readme(path: Path) -> None:
    if not path.is_file():
        raise RuntimeError(f"required HF file is missing: {README_PATH}")
    if not path.read_text(encoding="utf-8").strip():
        raise RuntimeError(f"required HF file is empty: {README_PATH}")


def _validate_cache(path: Path) -> int:
    if not path.is_file():
        raise RuntimeError(f"required HF file is missing: {CACHE_PATH}")
    with path.open("rb") as handle:
        if handle.read(2) != b"\x1f\x8b":
            raise RuntimeError(f"main cache is not gzip: {CACHE_PATH}")

    rows = 0
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise RuntimeError(
                        f"invalid JSONL in {CACHE_PATH} at line {line_number}"
                    ) from exc
                if not isinstance(record, dict):
                    raise RuntimeError(
                        f"non-object JSONL record in {CACHE_PATH} at line {line_number}"
                    )
                rows += 1
    except (gzip.BadGzipFile, EOFError, OSError) as exc:
        raise RuntimeError(f"cannot read gzip main cache: {CACHE_PATH}") from exc
    if rows == 0:
        raise RuntimeError(f"main cache contains no JSONL records: {CACHE_PATH}")
    return rows


def collect_local_files(snapshot_dir: Path) -> tuple[list[LocalFile], int]:
    snapshot_dir = snapshot_dir.resolve()
    _validate_readme(snapshot_dir / README_PATH)
    cache_rows = _validate_cache(snapshot_dir / CACHE_PATH)

    files: list[LocalFile] = []
    for relative_path in MIRROR_PATHS:
        path = snapshot_dir / relative_path
        if not path.exists():
            if relative_path in REQUIRED_PATHS:
                raise RuntimeError(f"required HF file is missing: {relative_path}")
            continue
        if not path.is_file():
            raise RuntimeError(f"HF mirror path is not a file: {relative_path}")
        files.append(
            LocalFile(
                path=relative_path,
                local_path=path,
                size=path.stat().st_size,
                sha256=_sha256(path),
            )
        )
    return files, cache_rows


def download_hf_snapshot(
    *,
    source_repo: str,
    token: Optional[str],
    snapshot_dir: Path,
) -> str:
    from huggingface_hub import HfApi, snapshot_download

    api = HfApi(token=token or None)
    info = api.dataset_info(repo_id=source_repo, revision="main")
    revision = getattr(info, "sha", None)
    if not revision:
        raise RuntimeError(f"could not resolve HF main revision for {source_repo}")
    snapshot_download(
        repo_id=source_repo,
        repo_type="dataset",
        revision=revision,
        allow_patterns=list(MIRROR_PATHS),
        local_dir=str(snapshot_dir),
    )
    return revision


def _remote_sha256(file_info: Any) -> Optional[str]:
    value = getattr(file_info, "sha256", None)
    if value:
        return str(value).removeprefix("sha256:").lower()
    lfs = getattr(file_info, "lfs", None)
    if isinstance(lfs, dict):
        value = lfs.get("oid") or lfs.get("sha256")
        if value:
            return str(value).removeprefix("sha256:").lower()
    return None


def list_remote_files(api: Any, target_repo: str) -> dict[str, Any]:
    entries = api.list_repo_files(
        repo_id=target_repo,
        repo_type="dataset",
        revision="master",
        recursive=True,
    )
    return {
        str(entry.path): entry
        for entry in entries
        if getattr(entry, "path", None) and not getattr(entry, "is_dir", False)
    }


def changed_files(files: Iterable[LocalFile], remote: dict[str, Any]) -> list[LocalFile]:
    changed: list[LocalFile] = []
    for local in files:
        entry = remote.get(local.path)
        if entry is None or int(getattr(entry, "size", -1)) != local.size:
            changed.append(local)
            continue
        remote_digest = _remote_sha256(entry)
        if remote_digest is None or remote_digest != local.sha256:
            changed.append(local)
    return changed


def stage_files(files: Iterable[LocalFile], staging_dir: Path) -> list[LocalFile]:
    staged: list[LocalFile] = []
    staging_root = staging_dir.resolve()
    for local in files:
        destination = (staging_root / local.path).resolve()
        try:
            destination.relative_to(staging_root)
        except ValueError as exc:
            raise RuntimeError(f"unsafe mirror path: {local.path}") from exc
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            destination.unlink()
        try:
            os.link(local.local_path, destination)
        except OSError:
            shutil.copy2(local.local_path, destination)
        staged.append(local)
    return staged


def verify_remote_files(files: Iterable[LocalFile], remote: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for local in files:
        entry = remote.get(local.path)
        if entry is None:
            errors.append(f"{local.path}: missing on ModelScope")
            continue
        remote_size = int(getattr(entry, "size", -1))
        if remote_size != local.size:
            errors.append(
                f"{local.path}: size mismatch (local={local.size}, remote={remote_size})"
            )
            continue
        remote_digest = _remote_sha256(entry)
        if remote_digest is None:
            errors.append(f"{local.path}: remote SHA-256 unavailable")
        elif remote_digest != local.sha256:
            errors.append(f"{local.path}: SHA-256 mismatch")
    return errors


def upload_staging(
    api: Any,
    *,
    target_repo: str,
    staging_dir: Path,
    tracker_path: Path,
    source_repo: str,
    source_revision: str,
    run_url: Optional[str],
    max_workers: int,
) -> None:
    description = f"Source: https://huggingface.co/datasets/{source_repo}/tree/{source_revision}"
    if run_url:
        description += f"\nGitHub Actions: {run_url}"
    api.upload_folder(
        repo_id=target_repo,
        repo_type="dataset",
        folder_path=str(staging_dir),
        path_in_repo="",
        revision="master",
        commit_message=f"chore(auto): mirror HF {source_revision}",
        commit_description=description,
        max_workers=max_workers,
        use_cache=True,
        tracker_path=str(tracker_path),
        disable_tqdm=True,
        sync_remote_repo=False,
    )


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024 or unit == "GiB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GiB"


def render_summary(
    *,
    source_repo: str,
    source_revision: str,
    target_repo: str,
    cache_rows: int,
    files: Sequence[LocalFile],
    changed: Sequence[LocalFile],
    dry_run: bool,
    run_url: Optional[str],
) -> str:
    skipped = len(files) - len(changed)
    uploaded_bytes = sum(item.size for item in changed)
    action = "Would upload" if dry_run else "Uploaded"
    lines = [
        "## ModelScope sync",
        "",
        f"- Mode: **{'dry-run' if dry_run else 'write'}**",
        f"- Source: `{source_repo}@{source_revision}`",
        f"- Target: [{target_repo}](https://www.modelscope.cn/datasets/{target_repo})",
        f"- Cache records: **{cache_rows:,}**",
        f"- Mirror files: **{len(files)}**",
        f"- {action}: **{len(changed)}** files ({_human_size(uploaded_bytes)}); unchanged: **{skipped}**",
    ]
    if changed:
        lines.append("- Changed paths: " + ", ".join(f"`{item.path}`" for item in changed))
    if run_url:
        lines.extend(["", f"[View workflow run]({run_url})"])
    return "\n".join(lines) + "\n"


_URL_QUERY_RE = re.compile(r"(?P<prefix>(?:https?://|/)[^\s?\"']*)\?[^\s\"']*")
_BEARER_RE = re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._~+/=-]+")
_SENSITIVE_VALUE_RE = re.compile(
    r"(?i)\b((?:access[_-]?token|api[_-]?key|token|secret|password|authorization|"
    r"cookie|session|signature|credential)[\w-]*\s*[=:]\s*)([^\s,;&]+)"
)


def safe_exception_message(exc: BaseException) -> str:
    text = str(exc)
    text = _URL_QUERY_RE.sub(r"\g<prefix>?<redacted>", text)
    text = _BEARER_RE.sub(r"\1***", text)
    return _SENSITIVE_VALUE_RE.sub(r"\1***", text)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-repo",
        default=os.getenv("PAPERVAULT_HF_REPO_ID"),
        help="HF dataset repo (default: PAPERVAULT_HF_REPO_ID)",
    )
    parser.add_argument(
        "--target-repo",
        default=os.getenv("MODELSCOPE_REPO_ID", DEFAULT_TARGET_REPO),
        help=f"ModelScope dataset repo (default: {DEFAULT_TARGET_REPO})",
    )
    parser.add_argument("--work-dir", type=Path, help="temporary snapshot/staging parent")
    parser.add_argument("--max-workers", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true", help="download and diff without uploading")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parser().parse_args(argv)
    if not args.source_repo:
        print("[!] PAPERVAULT_HF_REPO_ID or --source-repo is required.", file=sys.stderr)
        return 1
    token = os.getenv("MODELSCOPE_API_TOKEN")
    if not token:
        print("[!] MODELSCOPE_API_TOKEN is required.", file=sys.stderr)
        return 1
    if args.max_workers < 1:
        print("[!] --max-workers must be at least 1.", file=sys.stderr)
        return 1

    work_dir = args.work_dir or Path(tempfile.mkdtemp(prefix="papervault-modelscope-"))
    snapshot_dir = work_dir / "snapshot"
    staging_dir = work_dir / "staging"
    run_url = os.getenv("MODELSCOPE_SYNC_RUN_URL") or None

    try:
        from modelscope_hub import HubApi

        logging.getLogger("modelscope_hub").setLevel(logging.CRITICAL)
        api = HubApi(token=token)
        api.get_repo(repo_id=args.target_repo, repo_type="dataset")
        print(f"[+] ModelScope target is accessible: {args.target_repo}")

        for directory in (snapshot_dir, staging_dir):
            if directory.exists():
                shutil.rmtree(directory)
            directory.mkdir(parents=True)

        print(f"[*] Resolving and downloading HF snapshot: {args.source_repo}")
        source_revision = download_hf_snapshot(
            source_repo=args.source_repo,
            token=os.getenv("HF_TOKEN"),
            snapshot_dir=snapshot_dir,
        )
        readme_path = snapshot_dir / README_PATH
        readme_path.write_text(
            render_modelscope_readme(readme_path.read_text(encoding="utf-8")),
            encoding="utf-8",
        )
        (snapshot_dir / LOADER_PATH).write_text(MODELSCOPE_LOADER, encoding="utf-8")
        gitattributes_path = snapshot_dir / GITATTRIBUTES_PATH
        if gitattributes_path.is_file():
            gitattributes_path.write_text(
                render_modelscope_gitattributes(
                    gitattributes_path.read_text(encoding="utf-8")
                ),
                encoding="utf-8",
            )
        files, cache_rows = collect_local_files(snapshot_dir)
        print(f"[+] HF revision {source_revision}: {len(files)} mirror files, {cache_rows} papers")

        remote = list_remote_files(api, args.target_repo)
        changed = changed_files(files, remote)
        stage_files(changed, staging_dir)
        print(
            f"[*] ModelScope diff: {len(changed)} changed, "
            f"{len(files) - len(changed)} unchanged"
        )

        if changed and not args.dry_run:
            upload_staging(
                api,
                target_repo=args.target_repo,
                staging_dir=staging_dir,
                tracker_path=work_dir / "modelscope-upload-cache",
                source_repo=args.source_repo,
                source_revision=source_revision,
                run_url=run_url,
                max_workers=args.max_workers,
            )
            remote = list_remote_files(api, args.target_repo)
            errors = verify_remote_files(files, remote)
            if errors:
                raise RuntimeError("ModelScope verification failed: " + "; ".join(errors))
            print("[+] ModelScope upload and remote verification completed.")
        elif args.dry_run:
            print("[*] Dry-run: no ModelScope write performed.")
        else:
            print("[+] ModelScope already matches the HF mirror files; no upload needed.")

        summary = render_summary(
            source_repo=args.source_repo,
            source_revision=source_revision,
            target_repo=args.target_repo,
            cache_rows=cache_rows,
            files=files,
            changed=changed,
            dry_run=args.dry_run,
            run_url=run_url,
        )
        print(summary, end="")
        summary_path = os.getenv("GITHUB_STEP_SUMMARY")
        if summary_path:
            with Path(summary_path).open("a", encoding="utf-8") as handle:
                handle.write(summary)
        return 0
    except Exception as exc:
        error_message = safe_exception_message(exc)
        for secret in (token, os.getenv("HF_TOKEN")):
            if secret:
                error_message = error_message.replace(secret, "***")
        print(f"[!] ModelScope sync failed: {error_message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
