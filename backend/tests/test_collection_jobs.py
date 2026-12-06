"""Exercise job persistence/auth/cooldowns with an explicitly mocked transport."""

import json

from app.config import settings
from app.scrapers import ApprovedJsonLdAdapter, parse_jsonld
from app.seed import FIXTURES
from datetime import datetime, timezone, timedelta
from app.models import ScrapingJob
from app.main import job_lock


def configure(monkeypatch, tmp_path):
    path = tmp_path / "sources.json"
    path.write_text(
        json.dumps(
            [
                {
                    "id": "contract-test",
                    "name": "Contract Test",
                    "domain": "example.com",
                    "urls": ["https://example.com/p"],
                    "permission": "Test transport only",
                    "enabled": True,
                }
            ]
        )
    )
    monkeypatch.setattr(settings(), "source_config", str(path))
    monkeypatch.setattr(settings(), "data_mode", "live")
    monkeypatch.setattr(settings(), "admin_token", "test-token")
    return {"Authorization": "Bearer test-token"}


def test_collection_persists_and_caches_success(client, monkeypatch, tmp_path):
    headers = configure(monkeypatch, tmp_path)
    listing = parse_jsonld(
        (FIXTURES / "product-01.html").read_text(),
        "https://example.com/p",
        datetime.now(timezone.utc),
    )[0]
    monkeypatch.setattr(ApprovedJsonLdAdapter, "retrieve", lambda self: ([listing], []))
    assert (
        client.post(
            "/api/v1/admin/scraping-jobs", json={"source": "contract-test"}
        ).status_code
        == 401
    )
    response = client.post(
        "/api/v1/admin/scraping-jobs", json={"source": "contract-test"}, headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed" and response.json()["imported"] == 1
    assert (
        client.get("/api/v1/products/search", params={"q": "ASUS TUF A15"}).json()[
            "total"
        ]
        == 1
    )
    assert (
        client.post(
            "/api/v1/admin/scraping-jobs",
            json={"source": "contract-test"},
            headers=headers,
        ).status_code
        == 429
    )
    assert (
        client.get(
            "/api/v1/admin/scraping-jobs/" + response.json()["id"], headers=headers
        ).json()["status"]
        == "completed"
    )


def test_failed_job_has_cooldown_and_does_not_hold_lock(client, db, monkeypatch, tmp_path):
    headers = configure(monkeypatch, tmp_path)

    def fail(self):
        raise ValueError("Simulated transport failure")

    monkeypatch.setattr(ApprovedJsonLdAdapter, "retrieve", fail)
    for _ in range(2):
        response = client.post(
            "/api/v1/admin/scraping-jobs",
            json={"source": "contract-test"},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "failed"
        assert response.json()["imported"] == 0
        assert not job_lock.locked()
        retry = client.post(
            "/api/v1/admin/scraping-jobs",
            json={"source": "contract-test"}, headers=headers,
        )
        assert retry.status_code == 429
        assert 0 < int(retry.headers["Retry-After"]) <= 900
        job = db.get(ScrapingJob, response.json()["id"])
        job.started_at = datetime.now(timezone.utc) - timedelta(minutes=16)
        db.commit()


def test_empty_import_is_failed_not_completed(client, monkeypatch, tmp_path):
    headers = configure(monkeypatch, tmp_path)
    monkeypatch.setattr(ApprovedJsonLdAdapter, "retrieve", lambda self: ([], []))
    response = client.post(
        "/api/v1/admin/scraping-jobs", json={"source": "contract-test"}, headers=headers
    )
    assert response.json()["status"] == "failed"
    assert response.json()["errors"] == ["No product listings imported"]


def test_database_failure_before_collection_releases_lock(client, db, monkeypatch, tmp_path):
    from sqlalchemy.exc import OperationalError

    headers = configure(monkeypatch, tmp_path)
    def fail():
        raise OperationalError("commit", {}, Exception("Database unavailable"))
    monkeypatch.setattr(db, "commit", fail)
    response = client.post(
        "/api/v1/admin/scraping-jobs", json={"source": "contract-test"}, headers=headers
    )
    assert response.status_code == 503
    assert not job_lock.locked()


def test_cli_does_not_report_cooldown_as_success(monkeypatch):
    import httpx
    from app.collect import collect

    def respond(request):
        return httpx.Response(429, headers={"Retry-After": "900"})

    with httpx.Client(transport=httpx.MockTransport(respond), base_url="http://test") as client:
        reports = collect(client, ["contract-test"])
    assert reports == [{"source": "contract-test", "status": "cooldown", "imported": 0, "retry_after": "900"}]


def test_non_ascii_auth_is_rejected_not_a_server_error(monkeypatch):
    import pytest
    from fastapi import HTTPException
    from app.main import admin

    monkeypatch.setattr(settings(), "admin_token", "test-token")
    with pytest.raises(HTTPException) as exc:
        admin("Bearer invalid-\N{LATIN SMALL LETTER E WITH ACUTE}")
    assert exc.value.status_code == 401
