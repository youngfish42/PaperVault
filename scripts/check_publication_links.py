from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Sequence

import requests
from requests.exceptions import ConnectionError, RequestException, SSLError, Timeout

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "conf" / "publication_series.json"
USER_AGENT = "PaperVault-Link-Check/1.0 (+https://papervault.top/publications)"


@dataclass(frozen=True, slots=True)
class LinkResult:
    name: str
    url: str
    outcome: str
    http_status: Optional[int] = None
    final_url: Optional[str] = None
    error: Optional[str] = None
    attempts: int = 1


def check_link(
    name: str,
    url: str,
    *,
    session: requests.Session,
    timeout: float = 15.0,
    attempts: int = 2,
) -> LinkResult:
    max_attempts = max(1, attempts)
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = session.get(
                url,
                stream=True,
                timeout=timeout,
                headers={"User-Agent": USER_AGENT},
            )
            try:
                status = response.status_code
                final_url = response.url
                if 200 <= status < 400:
                    outcome = "ok"
                elif status in {404, 410}:
                    outcome = "broken"
                elif status in {401, 403, 429}:
                    outcome = "blocked"
                else:
                    outcome = "transient"
                result = LinkResult(
                    name=name,
                    url=url,
                    outcome=outcome,
                    http_status=status,
                    final_url=final_url,
                    attempts=attempt,
                )
                if outcome in {"ok", "blocked"} or attempt == max_attempts:
                    return result
                last_error = result
            finally:
                response.close()
        except SSLError as exc:
            result = LinkResult(
                name=name,
                url=url,
                outcome="broken",
                error=f"TLS: {exc}",
                attempts=attempt,
            )
            if attempt == max_attempts:
                return result
            last_error = result
        except (Timeout, ConnectionError) as exc:
            result = LinkResult(
                name=name,
                url=url,
                outcome="transient",
                error=f"{type(exc).__name__}: {exc}",
                attempts=attempt,
            )
            if attempt == max_attempts:
                return result
            last_error = result
        except RequestException as exc:
            result = LinkResult(
                name=name,
                url=url,
                outcome="transient",
                error=f"{type(exc).__name__}: {exc}",
                attempts=attempt,
            )
            if attempt == max_attempts:
                return result
            last_error = result
    assert last_error is not None
    return last_error


def check_registry(
    registry_path: Path,
    *,
    session_factory=requests.Session,
    workers: int = 6,
    timeout: float = 15.0,
    attempts: int = 2,
    names: Optional[Iterable[str]] = None,
) -> list[LinkResult]:
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    selected = set(names) if names else None
    links = [
        (name, metadata["homepage"])
        for name, metadata in data["series"].items()
        if metadata.get("homepage") and (selected is None or name in selected)
    ]

    def run(item: tuple[str, str]) -> LinkResult:
        name, url = item
        with session_factory() as session:
            return check_link(
                name,
                url,
                session=session,
                timeout=timeout,
                attempts=attempts,
            )

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(run, links))


def print_summary(results: Sequence[LinkResult]) -> None:
    outcomes = {key: 0 for key in ("ok", "blocked", "transient", "broken")}
    for result in results:
        outcomes[result.outcome] += 1
    print(
        f"Checked {len(results)} publication links: "
        + ", ".join(f"{key}={value}" for key, value in outcomes.items())
    )
    for outcome in ("broken", "transient", "blocked"):
        matching = [result for result in results if result.outcome == outcome]
        if not matching:
            continue
        print(f"\n{outcome.upper()}:")
        for result in matching:
            detail = (
                f"HTTP {result.http_status} -> {result.final_url}"
                if result.http_status is not None
                else result.error
            )
            print(f"- {result.name}: {result.url} ({detail})")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check publication homepage links")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument("--names", nargs="+")
    args = parser.parse_args(argv)

    results = check_registry(
        args.registry,
        workers=args.workers,
        timeout=args.timeout,
        attempts=args.attempts,
        names=args.names,
    )
    print_summary(results)
    return int(any(result.outcome == "broken" for result in results))


if __name__ == "__main__":
    sys.exit(main())
