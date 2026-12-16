"""Mirror the PaperVault README, main cache and README charts to ModelScope."""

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
GITATTRIBUTES_PATH = ".gitattributes"
CHART_PATHS = (
    "pics/stats/stats_overview.svg",
    "pics/stats/papers_by_category.svg",
    "pics/stats/papers_by_year.svg",
    "pics/stats/wordcloud.svg",
)
REQUIRED_PATHS = (README_PATH, CACHE_PATH, *CHART_PATHS)
OPTIONAL_PATHS = (GITATTRIBUTES_PATH,)
MIRROR_PATHS = (*REQUIRED_PATHS, *OPTIONAL_PATHS)
DEFAULT_TARGET_REPO = "youngfish42/PaperVault"


@dataclass(frozen=True)
class LocalFile:
    path: str
    local_path: Path
    size: int
    sha256: str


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
