from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence


def should_commit_collection(
    *,
    progress_changed: bool,
    force_mode: bool,
    baseline_count: int,
    current_count: int,
    new_papers: int,
) -> bool:
    return progress_changed and (
        force_mode or current_count > baseline_count or new_papers > 0
    )


def _read_new_papers(meta_path: Path) -> int:
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        value = meta.get("new_papers", 0) if isinstance(meta, dict) else 0
        return max(0, int(value))
    except (FileNotFoundError, json.JSONDecodeError, OSError, TypeError, ValueError):
        return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Decide whether collection artifacts should be committed."
    )
    parser.add_argument("--baseline", type=int, required=True)
    parser.add_argument("--current", type=int, required=True)
    parser.add_argument("--meta", type=Path, required=True)
    parser.add_argument("--progress-changed", choices=["true", "false"], required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    new_papers = _read_new_papers(args.meta)
    changed = should_commit_collection(
        progress_changed=args.progress_changed == "true",
        force_mode=args.force,
        baseline_count=args.baseline,
        current_count=args.current,
        new_papers=new_papers,
    )
    print(
        f"baseline_count={args.baseline} current_count={args.current} "
        f"new_papers={new_papers} progress_changed={args.progress_changed} "
        f"force_mode={str(args.force).lower()}",
        file=sys.stderr,
    )
    print("true" if changed else "false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
