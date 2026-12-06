"""Reproducible synthetic matching evaluation. No external calls or database."""

import json
from copy import deepcopy
from datetime import datetime, timezone

from app.scrapers import parse_jsonld
from app.seed import FIXTURES
from app.understanding import classify, recommendation


def evaluate():
    def fixture(filename):
        item = parse_jsonld(
            (FIXTURES / filename).read_text(),
            "https://fixture.invalid/evaluation",
            datetime(2026, 10, 1, tzinfo=timezone.utc),
        )[0].model_dump()
        return {**item, "lowest_price": item["price"]}

    base = fixture("product-01.html")
    reference = {**base, **base["specs"]}
    cases = [("same configuration", fixture("product-01-b.html"), "verified_exact")]
    for key, value in {
        "gpu": "RTX 3050",
        "processor": "I5-13420H",
        "ram_gb": 8,
        "storage_gb": 512,
        "memory_layout": "1x16GB",
        "refresh_hz": 165,
        "resolution": "2560x1440",
        "display_inches": 17.3,
    }.items():
        changed = deepcopy(base)
        changed["specs"][key] = value
        cases.append((f"conflicting {key}", changed, "incompatible"))
    missing = deepcopy(base)
    del missing["specs"]["gpu"]
    cases.append(("missing GPU", missing, "possible"))
    outcomes = [
        {
            "case": name,
            "expected": expected,
            "actual": classify(reference, candidate)[0],
        }
        for name, candidate, expected in cases
    ]
    predicted_exact = [r for r in outcomes if r["actual"] == "verified_exact"]
    precision = (
        sum(r["expected"] == "verified_exact" for r in predicted_exact)
        / len(predicted_exact)
        if predicted_exact
        else None
    )
    ranking = [
        recommendation(reference, fixture(name), base["price"])
        for name in ("product-02.html", "product-03.html", "product-06.html")
    ]
    ranking = sorted([r for r in ranking if r], key=lambda r: -r["score"])
    return {
        "dataset": "Synthetic, authored regression fixtures; not an independent market benchmark",
        "cases": len(outcomes),
        "correct": sum(r["actual"] == r["expected"] for r in outcomes),
        "exact_precision": precision,
        "outcomes": outcomes,
        "alternative_ranking": [
            {
                "model": r["product"]["model_number"],
                "score": r["score"],
                "differences": r["differences"],
            }
            for r in ranking
        ],
        "limitation": "One positive identity case; no human-rated relevance dataset, learned model or measured GPU performance.",
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
