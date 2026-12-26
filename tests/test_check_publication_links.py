from __future__ import annotations

import json
from pathlib import Path

import requests

from scripts import check_publication_links as checker


class FakeResponse:
    def __init__(self, status_code, url="https://example.org/final"):
        self.status_code = status_code
        self.url = url
        self.closed = False

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.calls = 0

    def get(self, *_args, **_kwargs):
        self.calls += 1
        outcome = next(self.outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_ok_and_blocked_statuses_do_not_require_retries():
    ok = checker.check_link(
        "ACL", "https://example.org", session=FakeSession([FakeResponse(200)])
    )
    blocked = checker.check_link(
        "ACL", "https://example.org", session=FakeSession([FakeResponse(403)])
    )

    assert ok.outcome == "ok"
    assert ok.attempts == 1
    assert blocked.outcome == "blocked"
    assert blocked.attempts == 1


def test_404_is_broken_after_confirmation_retry():
    session = FakeSession([FakeResponse(404), FakeResponse(404)])

    result = checker.check_link("FSE", "https://example.org", session=session)

    assert result.outcome == "broken"
    assert result.http_status == 404
    assert result.attempts == 2
    assert session.calls == 2


def test_server_errors_and_timeouts_are_transient():
    session = FakeSession([FakeResponse(502), requests.exceptions.Timeout("slow")])

    result = checker.check_link("INFOCOM", "https://example.org", session=session)

    assert result.outcome == "transient"
    assert result.attempts == 2
    assert "Timeout" in result.error


def test_tls_errors_are_broken():
    session = FakeSession([requests.exceptions.SSLError("bad certificate")])

    result = checker.check_link("ISCA", "https://example.org", session=session, attempts=1)

    assert result.outcome == "broken"
    assert result.attempts == 1
    assert "TLS" in result.error


def test_connection_errors_are_transient():
    session = FakeSession([requests.exceptions.ConnectionError("dns failed")])

    result = checker.check_link("SC", "https://example.org", session=session, attempts=1)

    assert result.outcome == "transient"
    assert result.error.startswith("ConnectionError")


def test_check_registry_skips_missing_homepages(tmp_path):
    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps(
            {
                "series": {
                    "KNOWN": {"homepage": "https://example.org"},
                    "UNKNOWN": {"homepage": None},
                }
            }
        ),
        encoding="utf-8",
    )
    session = FakeSession([FakeResponse(200)])

    results = checker.check_registry(
        registry,
        session_factory=lambda: _ContextSession(session),
        workers=1,
    )

    assert [result.name for result in results] == ["KNOWN"]


class _ContextSession:
    def __init__(self, session):
        self.session = session

    def __enter__(self):
        return self.session

    def __exit__(self, *_args):
        return False


def test_main_fails_only_for_broken_links(monkeypatch, capsys):
    results = [
        checker.LinkResult("OK", "https://example.org", "ok"),
        checker.LinkResult("BLOCKED", "https://example.org", "blocked"),
        checker.LinkResult("SLOW", "https://example.org", "transient"),
    ]
    monkeypatch.setattr(checker, "check_registry", lambda *_args, **_kwargs: results)

    assert checker.main([]) == 0
    assert "ok=1, blocked=1, transient=1, broken=0" in capsys.readouterr().out

    results.append(checker.LinkResult("BAD", "https://example.org", "broken", 404))
    monkeypatch.setattr(checker, "check_registry", lambda *_args, **_kwargs: results)
    assert checker.main([]) == 1
    assert "BAD: https://example.org" in capsys.readouterr().out


def test_link_check_workflow_is_scheduled_and_read_only():
    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github/workflows/publication_links.yml").read_text(
        encoding="utf-8"
    )

    assert "scripts/check_publication_links.py" in workflow
    assert "workflow_dispatch:" in workflow
    assert "contents: read" in workflow
    assert "contents: write" not in workflow
    assert "- cron:" in workflow
