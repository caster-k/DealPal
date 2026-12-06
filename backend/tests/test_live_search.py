"""Empty-catalog shopper flow and focused VAPT against owned application code.

Retailer transport is synthetic and explicitly intercepted; no retailer is scanned.
"""

import json
from pathlib import Path

import httpcore
import httpx
import pytest
from sqlalchemy import func, select

from app import live_search, scrapers
from app.config import settings
from app.models import Product
from app.reset_catalog import reset_catalog
from app.retailer_transport import PublicNetworkBackend


@pytest.fixture
def empty_lookup(client, db, monkeypatch, tmp_path):
    reset_catalog(db)
    monkeypatch.setattr(settings(), "data_mode", "live")
    path = tmp_path / "sources.json"
    path.write_text(json.dumps([{
        "id": "test-retailer", "name": "Test Retailer", "domain": "example.com",
        "seed_urls": ["https://example.com/"], "urls": [],
        "permission": "Mock transport only", "enabled": True,
    }]))
    monkeypatch.setattr(settings(), "source_config", str(path))
    live_search.cache.clear()
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()
    requests = []
    product = {
        "@type": "Product", "name": "Anker Power Bank 20000mAh 20W",
        "brand": {"name": "Anker"}, "description": "USB-C charging, 20000mAh capacity",
        "offers": {"@type": "Offer", "price": 3500, "priceCurrency": "NPR", "availability": "https://schema.org/InStock"},
    }
    routes = {
        "/robots.txt": (200, "User-agent: *\nDisallow: /private"),
        "/": (200, '<form action="/search"><input type="search" name="q"></form><a href="/unrelated">Laptop</a>'),
        "/search": (200, '<a href="/product/anker-powerbank">Anker Power Bank</a><a href="https://169.254.169.254/latest/meta-data">Power bank</a><a href="/private/powerbank">Power bank</a>'),
        "/product/anker-powerbank": (200, '<script type="application/ld+json">' + json.dumps(product) + '</script>'),
    }
    def handler(request):
        requests.append(request)
        status, content = routes[request.url.path]
        return httpx.Response(status, text=content)
    monkeypatch.setattr(scrapers, "RetailerTransport", lambda domain: httpx.MockTransport(handler))
    monkeypatch.setattr(scrapers.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))])
    monkeypatch.setattr(scrapers.ApprovedJsonLdAdapter, "pause", lambda self, delay: None)
    yield client, db, requests, routes
    live_search.cache.clear()
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()


def test_nothing_is_fetched_before_explicit_search(empty_lookup):
    client, db, requests, _ = empty_lookup
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/sources").json()["sources"][0]["id"] == "test-retailer"
    assert client.get("/api/v1/products/search").json()["total"] == 0
    assert client.get("/api/v1/products/search", params={"q": "powerbank"}).json()["total"] == 0
    assert not requests
    assert db.scalar(select(func.count()).select_from(Product)) == 0


def test_query_fetches_only_matching_data_and_displays_price_and_specs(empty_lookup):
    client, _, requests, _ = empty_lookup
    response = client.post("/api/v1/search/live", json={"query": "anker powerbank 20000mah"})
    assert response.status_code == 200, response.text
    assert response.json()["sources"][0]["imported"] == 1
    data = client.get("/api/v1/products/search", params={"q": "anker powerbank 20000mah"}).json()
    assert data["total"] == 1, data
    product = data["results"][0]
    assert product["lowest_listed_price"] == 3500
    assert product["specs"]["capacity_mah"] == 20000
    assert product["specs"]["output_watts"] == 20
    assert product["offers"][0]["quality"] != "web_snapshot"
    assert [r.url.path for r in requests] == ["/robots.txt", "/", "/search", "/product/anker-powerbank"]
    assert requests[2].url.params["q"] == "anker powerbank 20000mah"
    count = len(requests)
    cached = client.post("/api/v1/search/live", json={"query": "anker powerbank 20000mah"}).json()
    assert cached["cache_hit"] and len(requests) == count


def test_full_laptop_query_collects_by_model_then_applies_cpu_tier_and_specs(empty_lookup):
    client, _, requests, routes = empty_lookup
    query = "Lenovo LOQ 15 – Core i5, 16GB RAM, 512GB SSD, RTX 4050"
    routes["/search"] = (200, '<a href="/product/lenovo-loq-15">Lenovo LOQ 15</a>')
    routes["/product/lenovo-loq-15"] = (200, '<script type="application/ld+json">' + json.dumps({
        "@type": "Product", "name": "Lenovo LOQ 15 Intel Core i5-13450HX 16GB RAM 512GB SSD RTX 4050",
        "offers": {"price": 150000, "priceCurrency": "NPR"},
    }) + '</script>')
    response = client.post("/api/v1/search/live", json={"query": query})
    assert response.json()["sources"][0]["imported"] == 1
    assert requests[2].url.params["q"] == "Lenovo LOQ 15"
    data = client.get("/api/v1/products/search", params={"q": query}).json()
    assert data["total"] == 1 and data["model_query"] == "Lenovo LOQ 15"
    assert data["results"][0]["specs"]["processor"] == "I5-13450HX"
    wrong = client.get("/api/v1/products/search", params={"q": query.replace("Core i5", "Core i7")}).json()
    assert wrong["total"] == 0


def test_robots_refusal_keeps_catalog_empty(empty_lookup):
    client, db, requests, routes = empty_lookup
    routes["/robots.txt"] = (200, "User-agent: *\nDisallow: /")
    response = client.post("/api/v1/search/live", json={"query": "powerbank"})
    assert response.json()["sources"][0]["status"] == "unavailable"
    assert [r.url.path for r in requests] == ["/robots.txt"]
    assert db.scalar(select(func.count()).select_from(Product)) == 0


def test_asus_ryzen_rtx_query_recovers_after_busy_and_cooldown(empty_lookup):
    client, _, requests, routes = empty_lookup
    query = "ASUS TUF A15 ryzen 7 rtx 5060"
    routes["/search"] = (200, '<a href="/product/asus-tuf-a15">ASUS TUF A15</a>')
    routes["/product/asus-tuf-a15"] = (200, '<script type="application/ld+json">' + json.dumps({
        "@type": "Product", "name": "ASUS TUF A15 Ryzen 7 260 16GB RAM 512GB SSD RTX 5060",
        "offers": {"price": 150000, "priceCurrency": "NPR"},
    }) + '</script>')
    with live_search.domain_locks.setdefault("example.com", __import__("threading").Lock()):
        assert client.post("/api/v1/search/live", json={"query": query}).json()["sources"][0]["status"] == "cooldown"
    assert not requests
    live_search.last_attempt["example.com"] = live_search.time.monotonic()
    cooldown = client.post("/api/v1/search/live", json={"query": query}).json()
    assert cooldown["sources"][0]["status"] == "cooldown"
    assert 0 < cooldown["sources"][0]["retry_after_seconds"] <= 10
    assert not requests
    live_search.last_attempt["example.com"] -= 15
    completed = client.post("/api/v1/search/live", json={"query": query}).json()
    assert completed["sources"][0]["imported"] == 1
    data = client.get("/api/v1/products/search", params={"q": query}).json()
    assert data["total"] == 1
    assert data["results"][0]["specs"]["gpu"] == "RTX 5060"
    assert client.get("/api/v1/products/search", params={"q": query.replace("5060", "5070")}).json()["total"] == 0


@pytest.mark.parametrize("query,title,discovery,ram,storage", [
    ("ASUS TUF A15 ryzen 7 rtx 5060", "ASUS TUF A15 Ryzen 7 260 16GB RAM 512GB SSD RTX 5060", "ASUS TUF A15", 16, 512),
    ("ASUS TUF A15 ryzen 7 rtx 4060", "ASUS TUF A15 Ryzen 7 7435HS 16GB RAM 1TB SSD RTX 4060", "ASUS TUF A15", 16, 1024),
    ("macbook air m5 16gb 512gb", "Apple MacBook Air M5 16GB RAM 512GB SSD", "Apple MACBOOK AIR", 16, 512),
    ("asus tuf a15 ryzen 7 6800h 16gb 1tb", "ASUS TUF A15 Ryzen 7 6800H 16GB RAM 1TB SSD RTX 3060", "ASUS TUF A15", 16, 1024),
    ("asus tuf a 15 r7-6800h 16/1tb", "ASUS TUF A15 Ryzen 7 6800H 16GB RAM 1TB SSD RTX 3060", "ASUS TUF A15", 16, 1024),
    ("macbookair m5 16/512", "Apple MacBook Air M5 16GB RAM 512GB SSD", "Apple MACBOOK AIR", 16, 512),
])
def test_four_reported_queries_collect_and_search_synthetic_listings(empty_lookup, query, title, discovery, ram, storage):
    # These fixtures verify the pipeline, not whether the configuration is sold.
    client, _, requests, routes = empty_lookup
    routes["/search"] = (200, f'<a href="/product/test-laptop">{title}</a>')
    routes["/product/test-laptop"] = (200, '<script type="application/ld+json">' + json.dumps({
        "@type": "Product", "name": title,
        "offers": {"price": 150000, "priceCurrency": "NPR"},
    }) + '</script>')
    checked = client.post("/api/v1/search/live", json={"query": query}).json()
    assert checked["sources"][0]["imported"] == 1
    assert requests[2].url.params["q"] == discovery
    found = client.get("/api/v1/products/search", params={"q": query}).json()
    assert found["total"] == 1
    assert found["results"][0]["specs"]["ram_gb"] == ram
    assert found["results"][0]["specs"]["storage_gb"] == storage


def test_named_laptop_search_keeps_other_configurations_as_labeled_alternatives(empty_lookup):
    client, _, _, routes = empty_lookup
    query = "asus tufa15 ryzen7 rtx5060"
    routes["/search"] = (200, '<a href="/product/tuf-a15">ASUS TUF A15</a><a href="/product/tuf-a16">ASUS TUF A16</a>')
    for model in ("a15", "a16"):
        routes[f"/product/tuf-{model}"] = (200, '<script type="application/ld+json">' + json.dumps({
            "@type": "Product", "name": f"ASUS TUF {model.upper()} Ryzen 7 7435HS 16GB RAM 1TB SSD RTX 4060",
            "offers": {"price": 150000, "priceCurrency": "NPR"},
        }) + '</script>')
    checked = client.post("/api/v1/search/live", json={"query": query}).json()
    assert checked["sources"][0]["imported"] == 1
    found = client.get("/api/v1/products/search", params={"q": query}).json()
    assert found["total"] == 0 and not found["results"]
    assert len(found["alternatives"]) == 1
    assert found["alternatives"][0]["product"]["family"] == "TUF A15"
    assert any("RTX 4060" in difference and "RTX 5060" in difference for difference in found["alternatives"][0]["differences"])
    assert not client.get("/api/v1/products/search", params={"q": query, "mode": "exact"}).json()["alternatives"]


def test_live_search_checks_all_ten_configured_retailers(empty_lookup, monkeypatch):
    client, _, requests, _ = empty_lookup
    path = Path(__file__).resolve().parents[2] / "docs/sources.json"
    monkeypatch.setattr(settings(), "source_config", str(path))
    checked = []

    def fetch(source, query, **options):
        checked.append(source.id)
        return [], [], 0

    monkeypatch.setattr(live_search, "fetch_source", fetch)
    response = client.post("/api/v1/search/live", json={"query": "powerbank"})
    assert response.status_code == 200
    expected = [source.id for source in live_search.configured_sources()]
    assert len(expected) == 10
    assert sorted(checked) == sorted(expected)
    assert [source["id"] for source in response.json()["sources"]] == expected
    assert not requests


def test_all_ten_sources_can_start_together_and_job_times_wrap_fetch(empty_lookup, monkeypatch):
    import threading
    from datetime import datetime, timezone
    from app.models import ScrapingJob

    client, db, _, _ = empty_lookup
    monkeypatch.setattr(settings(), "source_config", str(Path(__file__).resolve().parents[2] / "docs/sources.json"))
    monkeypatch.setattr(settings(), "live_search_workers", 10)
    barrier = threading.Barrier(10)
    measured = {}
    def fetch(source, query, **options):
        barrier.wait(timeout=3)
        measured[source.id] = datetime.now(timezone.utc)
        return [], [], 0
    monkeypatch.setattr(live_search, "fetch_source", fetch)
    response = client.post("/api/v1/search/live", json={"query": "Lenovo LOQ"})
    assert response.status_code == 200 and len(measured) == 10
    for job in db.scalars(select(ScrapingJob)):
        if job.source in measured:
            assert job.started_at.replace(tzinfo=timezone.utc) <= measured[job.source]
            assert job.finished_at.replace(tzinfo=timezone.utc) >= measured[job.source]


def test_failed_store_retries_without_refetching_successful_store(empty_lookup, monkeypatch):
    from datetime import datetime, timezone
    from app.scrapers import Source, parse_jsonld
    from app.seed import FIXTURES

    client, _, _, _ = empty_lookup
    sources = [Source(name, name, name + ".example", [], "mock", True) for name in ("success", "failure")]
    monkeypatch.setattr(live_search, "configured_sources", lambda: sources)
    listing = parse_jsonld((FIXTURES / "product-01.html").read_text(), "https://success.example/product", datetime.now(timezone.utc))[0]
    calls = []
    def fetch(source, query, **options):
        calls.append(source.id)
        return ([listing], [], 0) if source.id == "success" else ([], ['{"code":"timeout"}'], 0)
    monkeypatch.setattr(live_search, "fetch_source", fetch)
    client.post("/api/v1/search/live", json={"query": "ASUS TUF A15"})
    for key, (expiry, result) in list(live_search.cache.items()):
        if key.endswith(":failure"):
            live_search.cache[key] = (0, result)
    live_search.last_attempt.clear()
    response = client.post("/api/v1/search/live", json={"query": "ASUS TUF A15"}).json()
    assert calls.count("success") == 1 and calls.count("failure") == 2
    assert not response["cache_hit"]
    assert response["sources"][0]["cache_hit"]


def test_retailer_retry_after_applies_to_different_queries(empty_lookup, monkeypatch):
    client, _, requests, _ = empty_lookup
    monkeypatch.setattr(scrapers, "RetailerTransport", lambda domain: httpx.MockTransport(
        lambda request: (requests.append(request) or httpx.Response(429, headers={"Retry-After": "900"}))
    ))
    client.post("/api/v1/search/live", json={"query": "powerbank"})
    live_search.last_attempt.clear()  # Even after the ordinary ten-second cooldown.
    response = client.post("/api/v1/search/live", json={"query": "speaker"})
    assert response.json()["sources"][0]["status"] == "cooldown"
    assert response.json()["sources"][0]["retry_after_seconds"] > 800
    assert len(requests) == 1


def test_search_form_preserves_functional_action_parameters(empty_lookup):
    client, _, requests, routes = empty_lookup
    routes["/"] = (200, '<form action="/search?type=product"><input type="search" name="q"></form>')
    client.post("/api/v1/search/live", json={"query": "powerbank"})
    assert requests[2].url.params["type"] == "product"


def test_search_page_structured_price_is_not_a_product_offer(empty_lookup):
    client, _, requests, routes = empty_lookup
    routes["/search"] = routes["/product/anker-powerbank"]
    response = client.post("/api/v1/search/live", json={"query": "anker powerbank"})
    assert response.json()["sources"][0]["imported"] == 0
    assert [request.url.path for request in requests] == ["/robots.txt", "/", "/search"]


def test_powerbank_query_discovers_plural_category_without_unrelated_pages(empty_lookup):
    client, _, requests, routes = empty_lookup
    routes["/"] = (200, '<a href="/collections/adapters">Power adapters</a>'
                    '<a href="/blog/powerbank">Power bank buying guide</a>'
                    '<a href="/collections/portable-chargers">Power Banks</a>')
    routes["/collections/portable-chargers"] = (200, '<a href="/product/anker-powerbank">Anker Power Bank 20000mAh</a>')
    response = client.post("/api/v1/search/live", json={"query": "powerbank 20000mah"})
    assert response.json()["sources"][0]["imported"] == 1
    assert [r.url.path for r in requests] == ["/robots.txt", "/", "/collections/portable-chargers", "/product/anker-powerbank"]


def test_unknown_electronic_item_uses_explicit_product_data(empty_lookup):
    client, _, _, routes = empty_lookup
    routes["/search"] = (200, '<a href="/product/acme-speaker">Acme Bluetooth speaker</a>')
    routes["/product/acme-speaker"] = (200, '<script type="application/ld+json">' + json.dumps({
        "@type": "Product", "name": "Acme Bluetooth speaker", "brand": "Acme",
        "description": "Portable speaker with USB-C charging",
        "offers": {"price": 4500, "priceCurrency": "NPR"},
    }) + '</script>')
    response = client.post("/api/v1/search/live", json={"query": "Acme Bluetooth speaker"})
    assert response.json()["sources"][0]["imported"] == 1
    data = client.get("/api/v1/products/search", params={"q": "Acme Bluetooth speaker"}).json()
    assert data["results"][0]["category"] == "electronics"
    assert data["results"][0]["specs"]["summary"] == "Portable speaker with USB-C charging"


@pytest.mark.parametrize("payload", [{"query": ""}, {"query": " "}, {"query": "x" * 151}, {"query": "powerbank", "url": "http://127.0.0.1"}])
def test_invalid_or_arbitrary_url_input_is_rejected(empty_lookup, payload):
    client, _, requests, _ = empty_lookup
    assert client.post("/api/v1/search/live", json=payload).status_code == 422
    assert not requests


@pytest.mark.parametrize("origin", ["https://evil.example", "http://[bad", "null"])
def test_cross_site_request_cannot_trigger_crawl(empty_lookup, origin):
    client, _, requests, _ = empty_lookup
    response = client.post("/api/v1/search/live", json={"query": "powerbank"}, headers={"Origin": origin})
    assert response.status_code == 403
    assert not requests


def test_unrelated_queries_cannot_start_concurrent_crawls(empty_lookup):
    client, _, requests, _ = empty_lookup
    with live_search.domain_locks.setdefault("example.com", __import__("threading").Lock()):
        response = client.post("/api/v1/search/live", json={"query": "powerbank"})
    assert response.json()["sources"][0]["status"] == "cooldown"
    assert not requests


def test_production_disables_bulk_collection_even_for_admin(empty_lookup, monkeypatch):
    client, _, requests, _ = empty_lookup
    monkeypatch.setattr(settings(), "app_env", "production")
    monkeypatch.setattr(settings(), "admin_token", "test-token")
    response = client.post("/api/v1/admin/scraping-jobs", json={"source": "test-retailer"},
                           headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 409
    assert not requests


def test_sql_payload_does_not_change_catalog(empty_lookup):
    client, db, requests, _ = empty_lookup
    response = client.get("/api/v1/products/search", params={"q": "'; DROP TABLE products; --"})
    assert response.status_code == 200 and response.json()["total"] == 0
    assert db.scalar(select(func.count()).select_from(Product)) == 0
    assert not requests


def test_overflowing_numeric_query_is_validation_error(empty_lookup):
    client, _, requests, _ = empty_lookup
    response = client.get("/api/v1/products/search", params={"q": "phone under " + "9" * 400})
    assert response.status_code == 422
    assert not requests


@pytest.mark.parametrize("address", ["127.0.0.1", "10.1.2.3", "169.254.169.254", "::1", "::ffff:127.0.0.1"])
def test_transport_blocks_private_and_metadata_addresses(monkeypatch, address):
    monkeypatch.setattr("socket.getaddrinfo", lambda *a, **k: [(2, 1, 6, "", (address, 443))])
    with pytest.raises(httpcore.ConnectError):
        PublicNetworkBackend("example.com").connect_tcp("example.com", 443)


def test_transport_pins_tcp_to_validated_address(monkeypatch):
    monkeypatch.setattr("socket.getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))])
    destinations = []
    monkeypatch.setattr(httpcore.SyncBackend, "connect_tcp", lambda self, host, port, **kwargs: destinations.append((host, port)))
    PublicNetworkBackend("example.com").connect_tcp("example.com", 443)
    assert destinations == [("93.184.216.34", 443)]


def test_wildcard_robots_rules_do_not_exponentially_backtrack():
    from app.robots import RobotsPolicy

    policy = RobotsPolicy("User-agent: *\nDisallow: /" + "*a" * 100 + "b$", "DealPalBot")
    assert policy.can_fetch("https://example.com/" + "a" * 200)


def test_reset_is_idempotent_and_keeps_seed_configuration(db):
    path = Path(settings().source_config)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    before = path.read_bytes()
    reset_catalog(db)
    reset_catalog(db)
    assert db.scalar(select(func.count()).select_from(Product)) == 0
    assert path.read_bytes() == before


def test_navigation_cache_reuses_discovery_but_fetches_prices_again(empty_lookup):
    client, _, requests, _ = empty_lookup
    first = client.post('/api/v1/search/live', json={'query': 'anker powerbank'}).json()
    assert first['sources'][0]['imported'] == 1
    first_time = client.get('/api/v1/products/search', params={'q': 'anker powerbank'}).json()['results'][0]['offers'][0]['checked_at']
    requests.clear()
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()
    second = client.post('/api/v1/search/live', json={'query': 'Anker powerbank 20W'}).json()
    assert second['sources'][0]['imported'] == 1
    # Power banks retain full discovery queries, but their homepage and robots are shared.
    assert not any(r.url.path in ('/', '/robots.txt') for r in requests)
    assert any(r.url.path == '/product/anker-powerbank' for r in requests)
    second_time = client.get('/api/v1/products/search', params={'q': 'anker powerbank'}).json()['results'][0]['offers'][0]['checked_at']
    assert second_time > first_time


def test_cached_robots_expires_and_new_denial_is_respected(empty_lookup):
    client, _, requests, routes = empty_lookup
    client.post('/api/v1/search/live', json={'query': 'anker powerbank'})
    requests.clear()
    live_search.cache.clear()
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()
    for key, (_, policy) in list(scrapers.robots_cache.items()):
        scrapers.robots_cache[key] = (0, policy)
    routes['/robots.txt'] = (200, 'User-agent: *\nDisallow: /')
    result = client.post('/api/v1/search/live', json={'query': 'anker powerbank'}).json()
    assert result['sources'][0]['imported'] == 0
    assert [r.url.path for r in requests] == ['/robots.txt']


def test_busy_domain_does_not_block_other_retailers(empty_lookup, monkeypatch):
    import threading
    from dataclasses import replace
    client, _, requests, _ = empty_lookup
    source = live_search.configured_sources()[0]
    other = replace(source, id='other', domain='other.example', name='Other')
    monkeypatch.setattr(live_search, 'configured_sources', lambda: [source, other])
    fetched = []
    def fetch(s, query, **options):
        fetched.append(s.id)
        return [], [], 0
    monkeypatch.setattr(live_search, 'fetch_source', fetch)
    with live_search.domain_locks.setdefault('example.com', threading.Lock()):
        result = client.post('/api/v1/search/live', json={'query': 'anker powerbank'}).json()
    assert fetched == ['other']
    assert [s['status'] for s in result['sources']] == ['cooldown', 'unavailable']
    assert not live_search.domain_locks['other.example'].locked()
    assert not requests


def test_navigation_caches_have_bounds_and_expiry(monkeypatch):
    from collections import OrderedDict
    clock = [100]
    monkeypatch.setattr(scrapers.time, 'monotonic', lambda: clock[0])
    cache = OrderedDict()
    for key in range(20):
        scrapers.remember(cache, key, str(key), 300, 16)
    assert len(cache) == 16 and scrapers.cached(cache, 0) is None
    assert scrapers.cached(cache, 19) == '19'
    clock[0] = 401
    assert scrapers.cached(cache, 19) is None


def test_laptop_refinement_shares_search_navigation_not_product_prices(empty_lookup):
    client, _, requests, routes = empty_lookup
    routes['/search'] = (200, '<a href="/product/loq">Lenovo LOQ i7 RTX 4060</a>')
    routes['/product/loq'] = (200, '<script type="application/ld+json">' + json.dumps({
        '@type': 'Product', 'name': 'Lenovo LOQ i7-13650HX RTX 4060 16GB RAM 1TB SSD',
        'offers': {'price': 150000, 'priceCurrency': 'NPR'},
    }) + '</script>')
    assert client.post('/api/v1/search/live', json={'query': 'Lenovo LOQ RTX 4060'}).json()['sources'][0]['imported'] == 1
    requests.clear()
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()
    assert client.post('/api/v1/search/live', json={'query': 'Lenovo LOQ i7 RTX 4060'}).json()['sources'][0]['imported'] == 1
    assert [r.url.path for r in requests] == ['/product/loq']


def test_fast_retailer_is_committed_before_slow_retailer_finishes(monkeypatch):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from app.scrapers import Source
    fast = Source('fast', 'Fast', 'fast.example', [], 'fixture', True)
    slow = Source('slow', 'Slow', 'slow.example', [], 'fixture', True)
    monkeypatch.setattr(live_search, 'configured_sources', lambda: [fast, slow])
    fast_committed, release_slow = threading.Event(), threading.Event()
    def fetch(source, query, **options):
        if source.id == 'slow':
            assert release_slow.wait(5)
        return [], [], 0
    monkeypatch.setattr(live_search, 'fetch_source', fetch)
    class RecordingSession:
        def execute(self, *args): return []
        def get(self, *args): return None
        def add(self, job): self.source = job.source
        def commit(self):
            if self.source == 'fast': fast_committed.set()
        def rollback(self): pass
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(live_search.lookup, 'progressive fixture', RecordingSession())
        try:
            assert fast_committed.wait(3)
            assert not future.done()
            assert live_search.domain_locks['slow.example'].locked()
        finally:
            release_slow.set()
        assert len(future.result(timeout=5)['sources']) == 2


def test_failed_ingestion_releases_domains_and_preserves_retry_after(monkeypatch):
    from app.scrapers import Source
    source = Source('broken', 'Broken', 'broken.example', [], 'fixture', True)
    monkeypatch.setattr(live_search, 'configured_sources', lambda: [source])
    cooldown = live_search.time.monotonic() + 3600
    monkeypatch.setattr(live_search, 'fetch_source', lambda *args, **kwargs: ([], [], cooldown))
    class BrokenSession:
        def execute(self, *args): return []
        def get(self, *args): return None
        def add(self, job): pass
        def commit(self): raise RuntimeError('fixture database failure')
        def rollback(self): pass
    with pytest.raises(RuntimeError, match='fixture database failure'):
        live_search.lookup('rollback fixture', BrokenSession())
    assert not live_search.domain_locks['broken.example'].locked()
    assert live_search.next_allowed['broken.example'] >= cooldown


def test_page_is_committed_before_its_retailer_finishes_without_double_ingestion(monkeypatch):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timezone
    from app.scrapers import Source, parse_jsonld

    source = Source('progress', 'Progress', 'progress.example', [], 'fixture', True)
    listing = parse_jsonld('<script type="application/ld+json">' + json.dumps({
        '@type': 'Product', 'name': 'Anker Power Bank 20000mAh',
        'offers': {'price': 3500, 'priceCurrency': 'NPR'},
    }) + '</script>', 'https://progress.example/product/bank', datetime.now(timezone.utc))[0]
    monkeypatch.setattr(live_search, 'configured_sources', lambda: [source])
    committed, release = threading.Event(), threading.Event()
    imports, db_threads, worker_threads = [], [], []

    def fetch(source, query, **options):
        worker_threads.append(threading.get_ident())
        options['on_listing'](listing)
        assert release.wait(5)
        return [listing], [], 0

    def ingest(db, retailer, item):
        imports.append(item)
        db_threads.append(threading.get_ident())

    class RecordingSession:
        def execute(self, *args): return []
        def get(self, *args): return object()
        def add(self, *args): pass
        def commit(self):
            if imports: committed.set()
        def rollback(self): pass

    monkeypatch.setattr(live_search, 'fetch_source', fetch)
    monkeypatch.setattr(live_search, 'ingest', ingest)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(live_search.lookup, 'Anker power bank', RecordingSession())
        try:
            assert committed.wait(3), 'A verified page must be visible before its retailer finishes'
            assert not future.done()
            assert live_search.domain_locks[source.domain].locked()
        finally:
            release.set()
        result = future.result(timeout=5)
    assert imports == [listing]
    assert db_threads[0] not in worker_threads
    assert result['sources'][0]['imported'] == 1
    assert result['sources'][0]['started_at'] <= result['sources'][0]['finished_at']


def test_known_product_link_is_refetched_before_navigation(empty_lookup):
    from app.models import PriceObservation
    client, db, requests, routes = empty_lookup
    query = 'anker powerbank 20000mah'
    assert client.post('/api/v1/search/live', json={'query': query}).json()['sources'][0]['imported'] == 1
    live_search.cache.clear()
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()
    scrapers.robots_cache.clear()
    scrapers.discovery_cache.clear()
    requests.clear()
    status, html = routes['/product/anker-powerbank']
    routes['/product/anker-powerbank'] = (status, html.replace('3500', '4200'))
    result = client.post('/api/v1/search/live', json={'query': query}).json()
    assert [r.url.path for r in requests][:2] == ['/robots.txt', '/product/anker-powerbank']
    assert result['sources'][0]['imported'] == 1
    product = client.get('/api/v1/products/search', params={'q': query}).json()['results'][0]
    assert product['lowest_listed_price'] == 4200
    assert db.scalar(select(func.count()).select_from(PriceObservation)) == 2


def test_known_link_with_changed_configuration_does_not_refresh_old_price(empty_lookup):
    client, _, _, routes = empty_lookup
    query = 'anker powerbank 20000mah'
    client.post('/api/v1/search/live', json={'query': query})
    original = client.get('/api/v1/products/search', params={'q': query}).json()['results'][0]['offers'][0]
    live_search.cache.clear()
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()
    status, html = routes['/product/anker-powerbank']
    routes['/product/anker-powerbank'] = (status, html.replace('20000', '10000').replace('3500', '2000'))
    result = client.post('/api/v1/search/live', json={'query': query}).json()
    assert result['sources'][0]['imported'] == 0
    current = client.get('/api/v1/products/search', params={'q': query}).json()['results'][0]['offers'][0]
    assert current['checked_at'] == original['checked_at']
    assert current['price'] == original['price']


def test_http_timeout_is_capped_by_remaining_source_budget(monkeypatch):
    import time
    source = scrapers.Source('deadline', 'Deadline', 'deadline.example', [], 'fixture', True)
    adapter = scrapers.ApprovedJsonLdAdapter(source)
    adapter.interactive = True
    adapter.deadline = time.monotonic() + 0.5
    monkeypatch.setattr(adapter, 'validate_url', lambda url: None)
    observed = []

    def handle(request):
        observed.append(request.extensions['timeout'])
        return httpx.Response(200, text='fixture')

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert adapter.fetch(client, 'https://deadline.example/product') == 'fixture'
    assert observed and all(0 < timeout <= 0.5 for timeout in observed[0].values())


def test_source_failure_after_publication_keeps_verified_listings_in_final_status(monkeypatch):
    source = scrapers.Source('partial-page', 'Partial', 'partial.example', [], 'fixture', True)
    listing = object()

    def retrieve(self, **options):
        options['on_listing'](listing)
        raise RuntimeError('fixture failure after a verified page')

    monkeypatch.setattr(scrapers.ApprovedJsonLdAdapter, 'retrieve', retrieve)
    published = []
    listings, errors, _ = live_search.fetch_source(source, 'fixture', on_listing=published.append)
    assert listings == published == [listing]
    assert json.loads(errors[-1]) == {'stage': 'lookup', 'code': 'RuntimeError'}


def test_missing_family_hints_require_title_identity(empty_lookup):
    client, db, _, routes = empty_lookup
    routes['/search'] = (200, '<a href="/product/lenovo-legion">Lenovo Legion 5</a>')
    routes['/product/lenovo-legion'] = (200, '<script type="application/ld+json">' + json.dumps({
        '@type': 'Product', 'name': 'Lenovo Legion 5 Ryzen 7 7435HS 16GB RAM 512GB SSD',
        'offers': {'price': 150000, 'priceCurrency': 'NPR'},
    }) + '</script>')
    client.post('/api/v1/search/live', json={'query': 'lenovo legion'})
    product = db.scalar(select(Product).where(Product.is_demo.is_(False)))
    assert product is not None
    product.family = None
    db.commit()
    sources = live_search.configured_sources()
    assert not any(live_search.known_product_urls('thinkpad', db, sources).values())
    assert not any(live_search.known_product_urls('lenovo yoga', db, sources).values())
    assert any(live_search.known_product_urls('lenovo legion', db, sources).values())


def test_transient_connection_failure_does_not_cache_empty_results(empty_lookup, monkeypatch):
    client, _, _, _ = empty_lookup
    original = live_search.fetch_source
    monkeypatch.setattr(live_search, 'fetch_source', lambda *a, **k: (
        [], [json.dumps({'stage': 'robots', 'code': 'ConnectError'})], 0))
    response = client.post('/api/v1/search/live', json={'query': 'anker powerbank'}).json()
    assert response['sources'][0]['imported'] == 0
    assert not live_search.cache
    live_search.last_attempt.clear()
    live_search.next_allowed.clear()
    monkeypatch.setattr(live_search, 'fetch_source', original)
    retried = client.post('/api/v1/search/live', json={'query': 'anker powerbank'}).json()
    assert not retried['cache_hit']
    assert retried['sources'][0]['imported'] == 1


def test_search_redirect_to_product_is_parsed_at_final_url(empty_lookup, monkeypatch):
    client, _, requests, routes = empty_lookup
    def handler(request):
        requests.append(request)
        if request.url.path == '/search':
            return httpx.Response(302, headers={'location': '/product/anker-powerbank'})
        status, content = routes[request.url.path]
        return httpx.Response(status, text=content)
    monkeypatch.setattr(scrapers, 'RetailerTransport', lambda domain: httpx.MockTransport(handler))
    result = client.post('/api/v1/search/live', json={'query': 'anker powerbank'}).json()
    assert result['sources'][0]['imported'] == 1
    assert [r.url.path for r in requests] == ['/robots.txt', '/', '/search', '/product/anker-powerbank']
    product = client.get('/api/v1/products/search', params={'q': 'anker powerbank'}).json()['results'][0]
    assert product['offers'][0]['source_url'] == 'https://example.com/product/anker-powerbank'


@pytest.mark.parametrize('target', ['https://evil.example/product', 'http://example.com/product',
    'https://example.com:444/product', 'https://user:pass@example.com/product', '/private/product', '/search'])
def test_redirect_targets_keep_host_robots_and_hop_limits(empty_lookup, monkeypatch, target):
    client, _, requests, routes = empty_lookup
    def handler(request):
        requests.append(request)
        if request.url.path == '/search':
            return httpx.Response(302, headers={'location': target})
        status, content = routes[request.url.path]
        return httpx.Response(status, text=content)
    monkeypatch.setattr(scrapers, 'RetailerTransport', lambda domain: httpx.MockTransport(handler))
    result = client.post('/api/v1/search/live', json={'query': 'anker powerbank'}).json()
    assert result['sources'][0]['imported'] == 0
    assert all(r.url.host == 'example.com' and r.url.path in {'/robots.txt', '/', '/search'} for r in requests)
    assert len(requests) <= 6


def test_budget_query_discovers_real_category_links(empty_lookup):
    _, _, _, _ = empty_lookup
    adapter = scrapers.ApprovedJsonLdAdapter(live_search.configured_sources()[0])
    html = '<a href="/gaming-laptops">Gaming Laptops</a><a href="/phones">Phones</a><form action="/search"><input name="q"></form>'
    links = adapter.query_links(html, 'https://example.com/', 'gaming laptop under 150k rtx 4050')
    assert 'https://example.com/gaming-laptops' in links
    assert 'https://example.com/phones' not in links
    assert any('q=RTX+4050+laptop' in url for url in links)
