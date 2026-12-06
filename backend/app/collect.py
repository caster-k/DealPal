"""Legacy collection helper retained for regression tests; bulk CLI is retired."""

import argparse

import httpx

from app.config import settings


def collect(client: httpx.Client, source_ids: list[str]) -> list[dict]:
    reports = []
    for source_id in source_ids:
        try:
            response = client.post(
                "/api/v1/admin/scraping-jobs",
                json={"source": source_id},
                headers={"Authorization": f"Bearer {settings().admin_token}"},
            )
            if response.status_code == 429:
                reports.append({
                    "source": source_id, "status": "cooldown", "imported": 0,
                    "retry_after": response.headers.get("Retry-After"),
                })
                continue
            response.raise_for_status()
            reports.append({"source": source_id, **response.json()})
        except httpx.HTTPError as exc:
            reports.append(
                {
                    "source": source_id,
                    "status": "failed",
                    "error_type": type(exc).__name__,
                }
            )
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.error(
        "Ahead-of-search collection is disabled. Submit a shopper search in the UI "
        "or use python -m app.verify_live --query 'YOUR PRODUCT QUERY'."
    )


if __name__ == "__main__":
    raise SystemExit(main())
