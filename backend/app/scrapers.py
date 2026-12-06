"""Bounded collection for reviewed product pages with JSON-LD/DOM parsers."""

import ipaddress
import json
import re
import socket
import time
import threading
from collections import deque, OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup
from pydantic import ValidationError

from app.schemas import ParsedListing, Specs
from app.understanding import BRANDS, interpret, norm, title_matches, classify, discovery_query
from app.product_types import product_category
from app.robots import RobotsPolicy
from app.retailer_transport import RetailerTransport
from app.urls import canonical_listing_url

USER_AGENT = "DealPalBot/0.1"
MAX_PAGES = 8
MAX_CANDIDATES = 200
MAX_DEPTH = 2
COLLECTION_BUDGET_SECONDS = 240
ROBOTS_TTL_SECONDS = 1800
DISCOVERY_TTL_SECONDS = 300
navigation_lock = threading.Lock()
robots_cache = OrderedDict()
discovery_cache = OrderedDict()


def cached(cache, key):
    with navigation_lock:
        item = cache.get(key)
        if item and item[0] > time.monotonic():
            cache.move_to_end(key)
            return item[1]
        cache.pop(key, None)
    return None


def remember(cache, key, value, ttl, limit):
    with navigation_lock:
        cache[key] = (time.monotonic() + ttl, value)
        cache.move_to_end(key)
        while len(cache) > limit:
            cache.popitem(last=False)


class CollectionStopped(ValueError):
    """Stop the entire source rather than repeatedly hitting a limited retailer."""


@dataclass
class Source:
    id: str
    name: str
    domain: str
    urls: list[str]
    permission: str
    enabled: bool = False
    adapter: str = "jsonld"
    seed_urls: list[str] = field(default_factory=list)
    query_budget_seconds: int = 20

    def __post_init__(self):
        if not 5 <= self.query_budget_seconds <= 45:
            raise ValueError("Source query budget must be between 5 and 45 seconds")


class Adapter(Protocol):
    def retrieve(self) -> tuple[list[ParsedListing], list[str]]: ...


def parse_jsonld(
    html: str, source_url: str, checked_at: datetime
) -> list[ParsedListing]:
    soup = BeautifulSoup(html, "html.parser")
    nodes = []
    graph = {}
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            payload = json.loads(script.string or script.get_text())
        except (ValueError, TypeError):
            continue
        queue = payload if isinstance(payload, list) else [payload]
        while queue:
            node = queue.pop()
            if not isinstance(node, dict):
                continue
            queue.extend(node.get("@graph", []))
            if isinstance(node.get("@id"), str) and len(node) > 1:
                identity = urljoin(source_url, node["@id"])
                if identity in graph and graph[identity] != node:
                    raise ValueError("Conflicting structured graph identity")
                graph[identity] = node
            kind = node.get("@type")
            if kind == "Product" or isinstance(kind, list) and "Product" in kind:
                nodes.append(node)
    def resolve(value):
        if isinstance(value, dict) and set(value) == {"@id"}:
            return graph.get(urljoin(source_url, value["@id"]), value)
        return value

    def page_identity(node):
        value = node.get("url") or node.get("@id")
        if not isinstance(value, str):
            return None
        parsed = urlparse(urljoin(source_url, value))
        # Captured Maxell product metadata uses its apex alias. This is identity
        # comparison only: no additional host is allowed by the HTTP transport.
        if urlparse(source_url).hostname == "www.maxell.com.np" and parsed.netloc == "maxell.com.np":
            parsed = parsed._replace(netloc="www.maxell.com.np")
        return canonical_listing_url(urlunparse(parsed))

    page = canonical_listing_url(source_url)
    if len(nodes) > 1:
        matches = [node for node in nodes if page_identity(node) == page]
        if len(matches) == 1:
            nodes = matches
        elif matches:
            offered = [node for node in matches if node.get("offers")]
            # Some stores publish a second relationship-only Product block.
            # Ignore it only when it agrees with the priced product's identity.
            if len(offered) == 1 and all(
                node.get("name") == offered[0].get("name") and all(
                    not node.get(key) or not offered[0].get(key) or node[key] == offered[0][key]
                    for key in ("sku", "model", "brand")
                ) for node in matches
            ):
                nodes = offered
    if len(nodes) > 1:
        raise ValueError(
            "Multiple product configurations require a retailer-specific adapter"
        )
    results = []
    for node in nodes:
        if page_identity(node) is not None and page_identity(node) != page:
            raise ValueError("Product identity does not match its URL")
        title = node.get("name", "")
        extracted = interpret(title, shopper=False)
        properties = {
            x["name"]: x.get("value")
            for x in node.get("additionalProperty", [])
            if isinstance(x, dict) and "name" in x
        }
        for key in Specs.model_fields:
            if (
                properties.get(key) is not None
                and extracted.get(key) is not None
                and norm(properties[key]) != norm(extracted[key])
            ):
                raise ValueError(
                    f"Conflicting title and structured specification: {key}"
                )
        # Only explicit, typed source properties or supported title evidence are used.
        specs = {k: properties.get(k, extracted.get(k)) for k in Specs.model_fields}
        specs["evidence"] = "; ".join(
            f"{k}: {'structured attribute' if properties.get(k) is not None else 'product title'}"
            for k, v in specs.items() if v is not None and k not in {"summary", "evidence"}
        ) or None
        if node.get("description"):
            specs["summary"] = BeautifulSoup(str(node["description"]), "html.parser").get_text(" ", strip=True)[:240]
        brand = resolve(node.get("brand", {}))
        brand = brand.get("name", "") if isinstance(brand, dict) else brand
        brand = BRANDS.get(str(brand).lower(), brand)
        if extracted.get("brand") and brand and norm(extracted["brand"]) != norm(brand):
            raise ValueError("Conflicting brand evidence")
        offers = resolve(node.get("offers", []))
        if isinstance(offers, dict):
            offers = [offers]
        if len(offers) > 1:
            raise ValueError(
                "Multiple offers on one URL require a retailer-specific adapter"
            )
        for offer in offers:
            offer = resolve(offer)
            if not isinstance(offer, dict) or offer.get("@type", "Offer") != "Offer":
                continue  # AggregateOffer lowPrice does not identify a purchasable configuration.
            availability = str(offer.get("availability", "")).split("/")[-1]
            condition = str(
                offer.get("itemCondition", node.get("itemCondition", ""))
            ).split("/")[-1]
            price = offer.get("price")
            if availability == "OutOfStock" and str(price) in {"0", "0.0", "0.00"}:
                price = None  # A zero stock placeholder is not a free product.
            for field, is_start in (("validFrom", True), ("priceValidUntil", False)):
                if value := offer.get(field):
                    boundary = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                    if boundary.tzinfo is None:
                        boundary = boundary.replace(tzinfo=timezone.utc)
                    outside = (
                        checked_at < boundary
                        if is_start
                        else (
                            checked_at.date() > boundary.date()
                            if len(str(value)) == 10
                            else checked_at > boundary
                        )
                    )
                    if outside:
                        price = None
            results.append(
                ParsedListing(
                    title=title,
                    brand=brand or extracted.get("brand") or "Unknown",
                    family=properties.get("family", extracted["family"]),
                    model_number=node.get("model"),
                    category=product_category(title)
                    or product_category(str(node.get("category", "")))
                    or "electronics",
                    condition={
                        "NewCondition": "new",
                        "UsedCondition": "used",
                        "RefurbishedCondition": "refurbished",
                    }.get(condition, "unknown"),
                    specs=Specs(**specs),
                    source_url=source_url,
                    # Remote images are intentionally not imported without separate reuse permission.
                    price=price,
                    currency=offer.get("priceCurrency", ""),
                    availability={
                        "InStock": "in_stock",
                        "OutOfStock": "out_of_stock",
                    }.get(availability, "unknown"),
                    warranty=properties.get("warranty"),
                    checked_at=checked_at,
                )
            )
    if not results:
        raise ValueError("No usable Product/Offer JSON-LD found")
    return results


def load_sources(path: str) -> list[Source]:
    return [Source(**item) for item in json.loads(Path(path).read_text())]


class ApprovedJsonLdAdapter:
    def __init__(self, source: Source):
        self.source = source
        self.last_request = 0.0
        self.request_interval = 0.75
        self.deadline = float("inf")
        self.interactive = False
        self.next_allowed_at = 0.0
        self.diagnostics = []
        self.link_priorities = {}
        self.search_urls = set()
        self.robots = None
        self.resolved_urls = {}
        self.metrics = {"fetched_pages": 0, "candidates": 0, "product_pages": 0,
                        "parser_attempts": 0, "validated_offers": 0,
                        "matching_rejections": 0, "duplicates": 0,
                        "http_attempts": 0, "http_seconds": 0.0, "wait_seconds": 0.0}

    def record_failure(self, stage, exc, url):
        detail = {"stage": stage, "url": url, "code": type(exc).__name__}
        if isinstance(exc, ValidationError):
            detail["code"] = "field_validation"
            detail["fields"] = [{"field": ".".join(map(str, e["loc"])), "reason": e["type"]} for e in exc.errors(include_input=False, include_url=False)]
        elif isinstance(exc, httpx.HTTPStatusError):
            detail["http_status"] = exc.response.status_code
        elif isinstance(exc, CollectionStopped):
            detail["code"] = "retry_after" if "Retry-After" in str(exc) else "time_budget"
        elif isinstance(exc, httpx.TimeoutException):
            detail["code"] = "timeout"
        elif isinstance(exc, ValueError):
            # Only repository-owned fixed errors, never page input or resolver details.
            message = str(exc)
            for fragment, code in (("identity does not match", "identity_mismatch"), ("canonical product identity", "identity_mismatch"), ("Multiple product", "ambiguous_product"), ("Multiple offers", "ambiguous_offer"), ("Variant", "variant_selection"), ("currency", "currency_unverified"), ("Conflicting", "conflicting_evidence"), ("Redirect", "redirect_review"), ("robots", "invalid_robots"), ("No usable", "unsupported_format"), ("Expected one WooCommerce", "unsupported_format")):
                if fragment in message:
                    detail["code"] = code
                    break
        self.diagnostics.append(detail)

    def pause(self, delay: float):
        if time.monotonic() + delay >= self.deadline:
            raise CollectionStopped("Collection time budget exhausted")
        time.sleep(delay)
        self.metrics["wait_seconds"] += delay

    def retry_delay(self, response: httpx.Response, attempt: int) -> float:
        delay = 2 ** (attempt + 1)
        value = response.headers.get("Retry-After")
        if value is not None:
            try:
                if value.isdigit():
                    requested = int(value)
                else:
                    until = parsedate_to_datetime(value)
                    requested = max(0, (until - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError, OverflowError) as exc:
                raise CollectionStopped("Invalid retailer Retry-After; stop this source") from exc
            self.next_allowed_at = max(self.next_allowed_at, time.monotonic() + requested)
            if requested > 60:
                raise CollectionStopped("Retailer Retry-After exceeds interactive retry budget")
            delay = max(delay, requested)
        return delay

    def validate_url(self, url: str):
        parsed = urlparse(url)
        if (
            len(url) > 2000
            or parsed.scheme != "https"
            or parsed.hostname != self.source.domain
            or parsed.port not in (None, 443)
            or parsed.username
            or parsed.password
        ):
            raise ValueError("URL is outside the approved HTTPS source")
        addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
        if not addresses or any(
            not ipaddress.ip_address(a[4][0]).is_global for a in addresses
        ):
            raise ValueError("Source must resolve exclusively to public addresses")

    def fetch(self, client: httpx.Client, url: str, *, redirects=0) -> str:
        self.validate_url(url)
        for attempt in range(3):
            self.pause(
                max(0, self.request_interval - (time.monotonic() - self.last_request))
            )
            self.last_request = time.monotonic()
            self.next_allowed_at = max(self.next_allowed_at, self.last_request + self.request_interval)
            request_started = time.monotonic()
            waited = self.metrics["wait_seconds"]
            self.metrics["http_attempts"] += 1
            try:
                # A late request must not get another full timeout beyond the
                # source's interactive deadline.
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    raise CollectionStopped("Collection time budget exhausted")
                with client.stream("GET", url, timeout=min(5 if self.interactive else 10, remaining)) as response:
                    if response.status_code in (429, 500, 502, 503, 504):
                        delay = self.retry_delay(response, attempt)
                        if attempt < 2:
                            self.pause(delay)
                            continue
                    if response.is_redirect:
                        if self.robots is None:
                            response.raise_for_status()  # No policy yet: fail closed on robots redirects.
                        if redirects >= 3 or not response.headers.get("location"):
                            raise ValueError("Redirect limit or missing target")
                        target = urljoin(url, response.headers["location"])
                        self.validate_url(target)
                        if self.robots is None or not self.robots.can_fetch(target):
                            raise ValueError("Redirect target requires robots approval")
                        html = self.fetch(client, target, redirects=redirects + 1)
                        self.resolved_urls[url] = self.resolved_urls.get(target, target)
                        return html
                    response.raise_for_status()
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        if time.monotonic() >= self.deadline:
                            raise CollectionStopped("Collection time budget exhausted")
                        data.extend(chunk)
                        if len(data) > 2_000_000:
                            raise ValueError("Source response exceeds 2 MB")
                    self.metrics["fetched_pages"] += 1
                    return data.decode("utf-8", errors="replace")
            except httpx.TransportError:
                if attempt == 2:
                    raise
                self.pause(2 ** (attempt + 1))
            finally:
                self.metrics["http_seconds"] += max(0, time.monotonic() - request_started - (self.metrics["wait_seconds"] - waited))
        raise ValueError("Source retries exhausted")

    def discover_links(self, html: str, base_url: str) -> list[str]:
        links = []
        for anchor in BeautifulSoup(html, "html.parser").select("a[href]"):
            if "nofollow" in anchor.get("rel", []):
                continue
            try:
                url = urljoin(base_url, anchor["href"])
                parsed = urlparse(url)
                if (
                    parsed.scheme != "https"
                    or parsed.hostname != self.source.domain
                    or parsed.port not in (None, 443)
                    or parsed.username
                    or parsed.password
                ):
                    continue
            except ValueError:
                continue
            # Strip marketing parameters and fragments, preserving functional queries.
            query = urlencode(
                [
                    (key, value)
                    for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                    if not key.lower().startswith("utm_")
                    and key.lower() not in {
                        "gad_source", "gad_campaignid", "gbraid", "wbraid", "gclid", "fbclid"
                    }
                ]
            )
            path = parsed.path or "/"
            if any(
                part.lower() in {"cart", "checkout", "account", "login", "logout", "admin"}
                for part in path.split("/")
            ) or "add-to-cart" in query.lower():
                continue
            if path.lower().endswith(
                (".jpg", ".png", ".webp", ".svg", ".pdf", ".zip", ".css", ".js")
            ):
                continue
            cleaned = urlunparse(
                ("https", self.source.domain, path, parsed.params, query, "")
            )
            cleaned = canonical_listing_url(cleaned)
            if cleaned not in links:
                links.append(cleaned)
            if len(links) >= MAX_CANDIDATES:
                break
        # Product links before navigation; do not assume every linked page is a product.
        return sorted(
            links,
            key=lambda url: not any(
                p in urlparse(url).path for p in ("/product/", "/products/")
            ),
        )

    def query_links(self, html: str, url: str, query: str) -> list[str]:
        """Discover actual GET search forms and query-relevant links at request time.

        No guessed search endpoints, external search engine, JavaScript execution,
        or unrelated catalog traversal. Every returned URL still needs robots approval.
        """
        requirements = interpret(query)
        spec_words = set()
        for key in ('processor', 'gpu', 'ram_gb', 'storage_gb'):
            value = requirements.get(key)
            if value is not None:
                spec_words.update(re.findall(r'[a-z0-9]+', str(value).casefold()))
                if key in ('ram_gb', 'storage_gb'):
                    spec_words.add(f'{value}gb')
                    if value % 1024 == 0:
                        spec_words.add(f'{value // 1024}tb')
        spec_words -= {'core', 'ultra', 'ryzen', 'ai', 'rtx', 'gtx'}
        query = discovery_query(query)
        if self.source.adapter in {"oliz", "itti"}:
            if self.source.adapter == "oliz":
                from app.oliz import collection_links
            else:
                from app.itti import collection_links
            html += collection_links(html, url, query)
        soup = BeautifulSoup(html, "html.parser")
        relevant = {}
        def search_text(value):
            value = re.sub(r"\bpower[\s_-]*banks?\b", "power bank", value.casefold())
            return " ".join(re.findall(r"[a-z0-9]+", value))
        normalized = search_text(query)
        words = {word for word in normalized.split() if len(word) > 1}
        distinctive = words - {"pro", "ultra", "max", "air", "laptop", "gaming", "oled", "intel", "amd", "core"}
        category_query = requirements["category"] == "laptop" and not any(
            requirements.get(key) for key in ("brand", "family", "model_number", "title_terms")
        )
        for anchor in soup.select("a[href]"):
            target = urljoin(url, anchor["href"])
            path = urlparse(target).path
            if any(part in {"blog", "blogs", "news"} for part in path.lower().split("/")):
                continue
            haystack = search_text(anchor.get_text(" ", strip=True) + " " + path)
            # "powerbank" must find "Power Banks", without spending the budget
            # on power adapters or blog prose. Count whole query tokens for rank.
            if "power bank" in normalized and "power bank" not in haystack:
                continue
            laptop_navigation = category_query and bool({"laptop", "laptops", "notebooks"} & set(haystack.split()))
            if distinctive and not distinctive.intersection(haystack.split()) and not laptop_navigation:
                continue
            score = len(words.intersection(haystack.split())) or int(laptop_navigation)
            if score:
                # Reuse the exact host/URL normalization and nofollow checks.
                for candidate in self.discover_links(str(anchor), url):
                    # Exact model tokens outrank generic brand/category links.
                    # Keep navigation as a fallback, but A14 must not outrank A15.
                    model_tokens = {w for w in words if re.search(r"[a-z]", w) and re.search(r"\d", w)}
                    priority = score * 10 + (100 if words <= set(haystack.split()) else 0)
                    priority += 15 * len(spec_words.intersection(haystack.split()))
                    if model_tokens and not model_tokens <= set(haystack.split()):
                        priority -= 20
                    relevant[candidate] = max(priority, relevant.get(candidate, -1000))
        searches = []
        for form in soup.find_all("form"):
            if form.get("method", "get").lower() != "get":
                continue
            field = form.select_one('input[type="search"][name], input[name="q"], input[name="s"], input[name="query"], input[name="search"]')
            if field is None:
                continue
            action = urljoin(url, form.get("action") or url)
            parsed = urlparse(action)
            if parsed.scheme != "https" or parsed.hostname != self.source.domain:
                continue
            hidden = [(item["name"], item.get("value", ""))
                      for item in form.select('input[type="hidden"][name]:not([disabled])')
                      if item["name"] != field["name"]]
            # Controls replace action parameters of the same name. Preserve
            # legitimate repeated controls (e.g. multiple selected categories).
            replaced = {field["name"], *(name for name, _ in hidden)}
            values = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                      if key not in replaced]
            values += hidden
            values.append((field["name"], query))
            target = urlunparse(parsed._replace(query=urlencode(values), fragment=""))
            # Check credentials/ports and resolve only later, immediately before fetch.
            if parsed.username or parsed.password or parsed.port not in (None, 443):
                continue
            if not any(part in parsed.path for part in ("/product/", "/products/")):
                searches.append(canonical_listing_url(target))
        ranked = sorted(relevant, key=lambda link: (-relevant[link], not any(
            part in urlparse(link).path for part in ("/product/", "/products/")
        )))
        for candidate, priority in relevant.items():
            self.link_priorities[candidate] = max(priority, self.link_priorities.get(candidate, -1000))
        for candidate in searches:
            self.link_priorities[candidate] = 80
            self.search_urls.add(candidate)
        return sorted(dict.fromkeys(searches + ranked), key=lambda link: -self.link_priorities[link])[:MAX_CANDIDATES]

    def retrieve(self, query: str | None = None, *, include_related: bool = False,
                 known_urls=(), on_listing=None) -> tuple[list[ParsedListing], list[str]]:
        if not self.source.enabled or not self.source.permission.strip():
            raise ValueError("Source is disabled or permission has not been documented")
        products, errors = [], []
        self.interactive = bool(query)
        self.request_interval = 0.75
        self.deadline = time.monotonic() + (self.source.query_budget_seconds if query else COLLECTION_BUDGET_SECONDS)
        requirements = interpret(query) if query else None
        # Navigation HTML is never ingested as a freshly checked price. Sharing
        # form/search responses by URL also shares normalized discovery queries.
        profile = (self.source.id, self.source.domain, self.source.adapter,
                   self.source.permission, tuple(self.source.seed_urls), USER_AGENT)
        navigation_keys = set()
        with httpx.Client(
            transport=RetailerTransport(self.source.domain),
            timeout=5 if query else 10,
            follow_redirects=False,
            trust_env=False,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            robots_url = f"https://{self.source.domain}/robots.txt"
            try:
                robots = cached(robots_cache, profile) if query else None
                if robots is None:
                    robots = RobotsPolicy(self.fetch(client, robots_url), USER_AGENT)
                    if query:
                        remember(robots_cache, profile, robots, ROBOTS_TTL_SECONDS, 64)
            except Exception as exc:
                self.record_failure("robots", exc, robots_url)
                raise
            self.request_interval = robots.interval
            self.robots = robots
            self.next_allowed_at = max(self.next_allowed_at, self.last_request + robots.interval)
            # Fail closed if robots cannot be fetched; requests remain sequential per domain.
            # Previously observed URLs are discovery hints only. Fetch and
            # validate their current pages under the same robots policy.
            direct = list(dict.fromkeys(known_urls))[:3] if query else []
            for url in direct:
                self.link_priorities[url] = 1000
            queue = deque((url, 1, False) for url in direct)
            queue.extend((url, 0, False) for url in self.source.urls[:MAX_PAGES])
            queue.extend((url, 0, True) for url in self.source.seed_urls[:MAX_PAGES])
            seen = set()
            pages = 0
            listing_keys = set()
            while queue and pages < MAX_PAGES and len(seen) < MAX_CANDIDATES:
                if query:
                    queue = deque(sorted(queue, key=lambda item: -self.link_priorities.get(item[0], 0)))
                url, depth, discover = queue.popleft()
                if url in seen:
                    continue
                seen.add(url)
                try:
                    if not robots.can_fetch(url):
                        errors.append(f"robots.txt disallows {url}")
                        self.diagnostics.append({"stage": "robots", "code": "robots_denied", "url": url})
                        continue
                    pages += 1  # Failed fetches also consume the page budget.
                    stage = "fetch"
                    navigation = query and discover and (depth == 0 or url in self.search_urls)
                    navigation_key = (profile, url)
                    html = cached(discovery_cache, navigation_key) if navigation else None
                    if html is None:
                        html = self.fetch(client, url)
                        if navigation and url not in self.resolved_urls:
                            remember(discovery_cache, navigation_key, html, DISCOVERY_TTL_SECONDS, 16)
                    url = self.resolved_urls.get(url, url)
                    if navigation:
                        navigation_keys.add(navigation_key)
                    if discover and depth < MAX_DEPTH:
                        links = self.query_links(html, url, query) if query else self.discover_links(html, url)
                        queued = {entry[0] for entry in queue} | seen
                        for link in links:
                            if link not in queued and len(queued) < MAX_CANDIDATES:
                                queue.append((link, depth + 1, True))
                                queued.add(link)
                                self.metrics["candidates"] += 1
                    if discover:
                        if depth == 0:
                            continue  # A seed homepage is never a product listing.
                        if url in self.search_urls:
                            self.diagnostics.append({"stage": "detection", "code": "discovery_page", "url": url})
                            continue
                        soup = BeautifulSoup(html, "html.parser")
                        # Landing/category pages are discovery inputs, never price listings.
                        has_product = any(re.search(r'"@type"\s*:\s*(?:"Product"|\[[^]]*"Product")', node.get_text()) for node in soup.select('script[type="application/ld+json"]'))
                        if not (has_product or soup.select('h1.product_title, .product-info-main h1 [itemprop="name"]')) and not (self.source.adapter in {"oliz", "itti"} and urlparse(url).path.startswith("/product/")):
                            self.diagnostics.append({"stage": "detection", "code": "discovery_page", "url": url})
                            continue
                    stage = "parse"
                    self.metrics["product_pages"] += 1
                    self.metrics["parser_attempts"] += 1
                    checked = datetime.now(timezone.utc)
                    if self.source.adapter == "woocommerce":
                        from app.retailer_parsers import parse_woocommerce

                        # Scoped DOM handles standard WooCommerce pages; JSON-LD
                        # is the fallback when the expected title selector is absent.
                        if BeautifulSoup(html, "html.parser").select(
                            "h1.product_title"
                        ):
                            parsed = parse_woocommerce(html, url, checked)
                        else:
                            parsed = parse_jsonld(html, url, checked)
                    elif self.source.adapter == "oliz":
                        from app.oliz import parse_product
                        parsed = parse_product(html, url, checked)
                    elif self.source.adapter == "itti":
                        from app.itti import parse_product
                        parsed = parse_product(html, url, checked)
                    elif self.source.adapter == "jsonld":
                        # Capability-based fallback shared by all ordinary stores.
                        # Invalid/ambiguous structured products never fall through
                        # to a weaker DOM parser just to obtain a price.
                        soup = BeautifulSoup(html, "html.parser")
                        has_product = any(re.search(r'"@type"\s*:\s*(?:"Product"|\[[^]]*"Product")', node.get_text()) for node in soup.select('script[type="application/ld+json"]'))
                        if not has_product and soup.select('.product-info-main h1 [itemprop="name"]'):
                            from app.retailer_parsers import parse_magento
                            parsed = parse_magento(html, url, checked)
                        elif not has_product and soup.select("h1.product_title"):
                            from app.retailer_parsers import parse_woocommerce
                            parsed = parse_woocommerce(html, url, checked)
                        else:
                            parsed = parse_jsonld(html, url, checked)
                    else:
                        raise ValueError("Unknown source adapter")
                    for listing in parsed:
                        self.metrics["validated_offers"] += 1
                        if requirements:
                            candidate = listing.model_dump()
                            if not title_matches(requirements["title_terms"], listing.title):
                                self.metrics["matching_rejections"] += 1
                                self.diagnostics.append({"stage": "matching", "code": "model_mismatch", "url": url})
                                continue
                            if requirements.get("family") and not listing.family and not title_matches(re.findall(r"[a-z0-9]+", requirements["family"].casefold()), listing.title):
                                self.metrics["matching_rejections"] += 1
                                self.diagnostics.append({"stage": "matching", "code": "model_mismatch", "url": url})
                                continue
                            if classify(requirements, candidate)[0] == "incompatible":
                                # Preserve observed configurations of a named laptop
                                # for the separate alternatives section. Catalog
                                # matching still enforces every requested spec.
                                identity = {key: requirements.get(key) for key in (
                                    "category", "brand", "family", "model_number", "condition",
                                )}
                                related = (include_related and requirements.get("category") == "laptop"
                                           and (requirements.get("family") or requirements.get("model_number") or requirements["title_terms"])
                                           and classify(identity, candidate)[0] != "incompatible")
                                if not related:
                                    self.metrics["matching_rejections"] += 1
                                    self.diagnostics.append({"stage": "matching", "code": "specification_mismatch", "url": url})
                                    continue
                        identity = (canonical_listing_url(str(listing.source_url)), listing.source_variant)
                        if identity in listing_keys:
                            self.metrics["duplicates"] += 1
                            continue
                        listing_keys.add(identity)
                        products.append(listing)
                        if on_listing is not None:
                            on_listing(listing)
                    # Query-ranked links are fetched first. Once three matching
                    # configurations are verified, avoid extra related pages.
                    primary = ('processor', 'gpu', 'ram_gb', 'storage_gb')
                    if (requirements and requirements.get('category') == 'laptop'
                            and any(requirements.get(k) is not None for k in primary)
                            and sum(item.price is not None
                                    and all(requirements.get(k) is None or getattr(item.specs, k) is not None for k in primary)
                                    and classify(requirements, item.model_dump())[0] != 'incompatible'
                                    for item in products) >= 3):
                        break
                except CollectionStopped as exc:
                    self.record_failure("budget", exc, url)
                    errors.append(str(exc))
                    break
                except httpx.HTTPStatusError as exc:
                    self.record_failure("fetch", exc, url)
                    errors.append(f"Source page returned HTTP {exc.response.status_code}: {url}")
                    if exc.response.status_code in (401, 403, 429, 503):
                        break
                except (ValueError, httpx.HTTPError) as exc:
                    self.record_failure(stage, exc, url)
                    errors.append(
                        f"Could not import page {url}: {type(exc).__name__}"
                    )
        if query and not products:
            # Re-discover stale forms/links on the next explicit shopper lookup.
            with navigation_lock:
                for key in navigation_keys:
                    discovery_cache.pop(key, None)
        if not products and not errors:
            code = ("model_mismatch" if self.metrics["matching_rejections"] else
                    "no_usable_offer" if self.metrics["product_pages"] else
                    "no_candidates" if not self.metrics["candidates"] else "unsupported_page_type")
            self.diagnostics.append({"stage": "discovery", "code": code})
            errors.append(
                "No supported product listings found within the seed discovery budget"
            )
        return products, errors
