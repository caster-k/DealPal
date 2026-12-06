"""Offline transport contracts, not claims of working retailer integrations."""

from pathlib import Path

import httpx
import pytest

from app import scrapers
from app.robots import RobotsPolicy
from app.scrapers import ApprovedJsonLdAdapter, Source, USER_AGENT, load_sources
from app.seed import FIXTURES


@pytest.fixture
def transport(monkeypatch):
    requests = []
    clock = [100.0]
    routes = {
        "/robots.txt": (200, "User-agent: *\nDisallow: /private"),
        "/": (200, '<a href="/product/a">Product</a>'),
        "/product/a": (200, (FIXTURES / "product-01.html").read_text()),
    }

    def handle(request):
        requests.append((str(request.url), clock[0], request.headers["user-agent"]))
        response = routes[request.url.raw_path.decode()]
        if callable(response):
            return response(request)
        return httpx.Response(response[0], text=response[1])

    client = httpx.Client
    def mocked_client(**kwargs):
        kwargs.pop("transport").close()
        return client(transport=httpx.MockTransport(handle), **kwargs)
    monkeypatch.setattr(scrapers.httpx, "Client", mocked_client)
    monkeypatch.setattr(scrapers.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))])
    monkeypatch.setattr(scrapers.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(scrapers.time, "sleep", lambda delay: clock.__setitem__(0, clock[0] + delay))
    source = Source("test", "Test", "example.com", [], "Mock transport only", True, seed_urls=["https://example.com/"])
    return ApprovedJsonLdAdapter(source), routes, requests


def test_ten_requested_seeds_are_canonical_and_not_claimed_verified():
    sources = {s.id: s for s in load_sources(str(Path(__file__).resolve().parents[2] / "docs/sources.json"))}
    expected = {
        "hukut": "hukut.com", "maxell": "www.maxell.com.np",
        "itti": "itti.com.np", "oliz": "www.olizstore.com",
        "bigbyte": "bigbyte.com.np", "mudita": "mudita.com.np",
        "nagmani": "nagmani.com.np", "neostore": "www.neostore.com.np",
        "megatech": "www.megatech.com.np", "infotechs": "infotechsnepal.com.np",
    }
    for source_id, domain in expected.items():
        source = sources[source_id]
        assert source.seed_urls == [f"https://{domain}/"]
        assert source.domain == domain
        assert source.urls == []
        assert source.enabled
    assert set(sources) == set(expected)


def test_seed_discovery_imports_product_and_deduplicates_tracking(transport):
    adapter, routes, requests = transport
    routes["/"] = (200, '''<a href="/private">Blocked</a>
        <a href="/product/a?gclid=advert&utm_source=ad#details">A</a>
        <a href="/product/a">Duplicate</a>
        <a href="https://other.example/product/x">External</a>
        <a href="http://example.com/insecure">HTTP</a>
        <a href="/cart">Cart</a><a href="/download.pdf">PDF</a>
        <a href="/ignored" rel="nofollow">Ignored</a>''')
    products, errors = adapter.retrieve()
    assert len(products) == 1 and products[0].price == 142000
    assert str(products[0].source_url) == "https://example.com/product/a"
    assert errors == ["robots.txt disallows https://example.com/private"]
    assert [url for url, _, _ in requests] == ["https://example.com/robots.txt", "https://example.com/", "https://example.com/product/a"]
    assert all(agent == USER_AGENT for _, _, agent in requests)


@pytest.mark.parametrize("status,body", [(403, "Forbidden"), (404, "Missing"), (503, "Unavailable"), (200, "<html>Challenge</html>"), (200, "Service unavailable")])
def test_unavailable_or_invalid_robots_never_fetches_seed(transport, status, body):
    adapter, routes, requests = transport
    routes["/robots.txt"] = (status, body)
    with pytest.raises((ValueError, httpx.HTTPError)):
        adapter.retrieve()
    assert all(url.endswith("/robots.txt") for url, _, _ in requests)


def test_disallowed_seed_is_never_fetched(transport):
    adapter, routes, requests = transport
    routes["/robots.txt"] = (200, "User-agent: *\nDisallow: /")
    products, errors = adapter.retrieve()
    assert products == [] and "robots.txt disallows" in errors[0]
    assert len(requests) == 1


def test_rate_limits_apply_to_retries_and_every_page(transport):
    adapter, routes, requests = transport
    routes["/robots.txt"] = (200, "User-agent: DealPalBot\nCrawl-delay: 5.5\nRequest-rate: 1/9")
    attempts = [0]

    def retry(request):
        attempts[0] += 1
        return httpx.Response(503 if attempts[0] == 1 else 200, text='<a href="/product/a">A</a>')

    routes["/"] = retry
    products, errors = adapter.retrieve()
    assert len(products) == 1 and not errors
    assert len(requests) == 4
    assert all(b[1] - a[1] >= 9 for a, b in zip(requests, requests[1:]))


def test_retailer_retry_after_is_honored(transport):
    adapter, routes, requests = transport
    attempts = [0]

    def limited(request):
        attempts[0] += 1
        if attempts[0] == 1:
            return httpx.Response(429, headers={"Retry-After": "20"})
        return httpx.Response(200, text='<a href="/product/a">Product</a>')

    routes["/"] = limited
    products, errors = adapter.retrieve()
    assert len(products) == 1 and not errors
    assert requests[2][1] - requests[1][1] >= 20


@pytest.mark.parametrize("retry_after", ["3600", "invalid"])
def test_long_or_invalid_retry_after_stops_whole_source(transport, retry_after):
    adapter, routes, requests = transport
    adapter.source.urls = ["https://example.com/product/a"]
    routes["/product/a"] = lambda request: httpx.Response(429, headers={"Retry-After": retry_after})
    products, errors = adapter.retrieve()
    assert not products and "Retry-After" in errors[0]
    assert len(requests) == 2  # Does not continue to homepage on a limited source.


def test_collection_deadline_stops_slow_source(transport, monkeypatch):
    adapter, _, requests = transport
    monkeypatch.setattr(scrapers, "COLLECTION_BUDGET_SECONDS", 1)
    products, errors = adapter.retrieve()
    assert not products and "time budget" in errors[0]
    assert len(requests) == 2


def test_redirects_are_not_followed(transport):
    adapter, routes, requests = transport
    routes["/"] = lambda request: httpx.Response(302, headers={"Location": "https://other.example/private"})
    products, errors = adapter.retrieve()
    assert not products and errors
    assert len(requests) == 2


def test_discovery_is_bounded_and_does_not_invent_products(transport):
    adapter, routes, requests = transport
    routes["/"] = (200, "".join(f'<a href="/category/{i}">Category</a>' for i in range(300)))
    for i in range(300):
        routes[f"/category/{i}"] = (200, "No product data")
    products, errors = adapter.retrieve()
    assert not products and "No supported product" in errors[0]
    assert len(requests) == 9  # robots + eight content pages


def test_discovery_stops_after_two_link_hops(transport):
    adapter, routes, requests = transport
    routes["/"] = (200, '<a href="/category">Category</a>')
    routes["/category"] = (200, '<a href="/subcategory">Subcategory</a>')
    routes["/subcategory"] = (200, '<a href="/product/a">Too deep</a>')
    products, errors = adapter.retrieve()
    assert not products and errors
    assert len(requests) == 4


def test_explicit_product_urls_still_work(transport):
    adapter, _, requests = transport
    adapter.source.seed_urls = []
    adapter.source.urls = ["https://example.com/product/a"]
    products, errors = adapter.retrieve()
    assert len(products) == 1 and not errors and len(requests) == 2


def test_homepage_product_snippet_is_never_imported_as_a_listing(transport):
    adapter, routes, _ = transport
    routes["/"] = (200, (FIXTURES / "product-01.html").read_text())
    products, errors = adapter.retrieve()
    assert not products and "No supported product" in errors[0]


def test_functional_queries_are_preserved_and_checked_against_robots(transport):
    adapter, routes, requests = transport
    routes["/robots.txt"] = (200, "User-agent: *\nDisallow: /*?variant=*")
    routes["/"] = (200, '<a href="/product/a?variant=256&amp;gclid=ad#specs">Variant</a>')
    products, errors = adapter.retrieve()
    assert not products
    assert errors == ["robots.txt disallows https://example.com/product/a?variant=256"]
    assert len(requests) == 2


def test_private_dns_addresses_are_rejected_before_any_request(transport, monkeypatch):
    adapter, _, requests = transport
    monkeypatch.setattr(
        scrapers.socket, "getaddrinfo",
        lambda *a, **k: [(2, 1, 6, "", ("127.0.0.1", 443))],
    )
    with pytest.raises(ValueError, match="public addresses"):
        adapter.retrieve()
    assert not requests


def test_robots_redirect_is_not_followed(transport):
    adapter, routes, requests = transport
    routes["/robots.txt"] = lambda request: httpx.Response(
        302, headers={"Location": "https://other.example/robots.txt"}
    )
    with pytest.raises(httpx.HTTPError):
        adapter.retrieve()
    assert len(requests) == 1


def test_robots_transport_failure_never_reaches_seed(transport):
    adapter, routes, requests = transport

    def fail(request):
        raise httpx.ConnectError("Simulated DNS failure", request=request)

    routes["/robots.txt"] = fail
    with pytest.raises(httpx.ConnectError):
        adapter.retrieve()
    assert len(requests) == 3
    assert all(url.endswith("/robots.txt") for url, _, _ in requests)


@pytest.mark.parametrize("body", ["", "# No restrictions", "User-agent: *\nDisallow:"])
def test_valid_empty_rules_allow_collection(transport, body):
    adapter, routes, _ = transport
    routes["/robots.txt"] = (200, body)
    products, errors = adapter.retrieve()
    assert len(products) == 1 and not errors


@pytest.mark.parametrize("url,allowed", [
    ("/private/a", False), ("/private/public/a", True),
    ("/product/a?sort=asc", False), ("/product/a?variant=256", True),
    ("/file.pdf", False), ("/file.pdf/more", True), ("/equal", True),
    ("/pr%69vate/a", False),
])
def test_robots_wildcards_queries_longest_rule_and_allow_ties(url, allowed):
    policy = RobotsPolicy("""User-agent: *
Disallow: /private
Allow: /private/public
Disallow: /*?sort=*
Disallow: /*.pdf$
Disallow: /equal
Allow: /equal
""", USER_AGENT)
    assert policy.can_fetch("https://example.com" + url) is allowed


def test_specific_agent_groups_are_merged_and_override_wildcard():
    policy = RobotsPolicy("""User-agent: *
Disallow: /
User-agent: dealpalbot
Disallow: /a
Crawl-delay: 4
User-agent: SomeOtherBot
Disallow: /
User-agent: DealPalBot
Disallow: /b
Request-rate: 1/7
""", USER_AGENT)
    assert policy.can_fetch("https://example.com/ok")
    assert not policy.can_fetch("https://example.com/a")
    assert not policy.can_fetch("https://example.com/b")
    assert policy.interval == 7


@pytest.mark.parametrize("rule", ["Crawl-delay: 61", "Crawl-delay: NaN", "Crawl-delay: invalid", "Request-rate: 0/10", "Request-rate: inf/10"])
def test_unusable_rate_policy_stops_before_seed(transport, rule):
    adapter, routes, requests = transport
    routes["/robots.txt"] = (200, "User-agent: *\n" + rule)
    with pytest.raises(ValueError):
        adapter.retrieve()
    assert len(requests) == 1
