"""ITTI's public server-rendered Flight data. No JavaScript or private APIs.

Only product identities are used on collection pages. Prices are accepted only
from the matching canonical product page and its single selected price record.
"""
import html as html_module
import json
import re
from urllib.parse import unquote, urlparse

from bs4 import BeautifulSoup

from app.understanding import classify, interpret, title_matches


def _payloads(html):
    if len(html.encode("utf-8")) > 2_000_000:
        raise ValueError("Public page exceeds supported size")
    chunks = []
    for script in BeautifulSoup(html, "html.parser").find_all("script"):
        match = re.fullmatch(r"self\.__next_f\.push\((\[.*\])\);?", script.get_text(), re.S)
        if not match:
            continue
        try:
            chunk = json.loads(match[1])
        except ValueError:
            continue
        if len(chunk) == 2 and chunk[0] == 1 and isinstance(chunk[1], str):
            chunks.append(chunk[1])
    # Flight's T records are UTF-8 byte-length-prefixed, not newline-delimited.
    # Skip their contents so embedded markup cannot impersonate a JSON record.
    stream = "".join(chunks).encode("utf-8")
    offset, records = 0, []
    while offset < len(stream):
        if stream[offset:offset + 1] == b"\n":
            offset += 1
            continue
        prefix = re.match(rb"[0-9a-f]*:", stream[offset:])
        if prefix is None:
            raise ValueError("Unsupported public Flight framing")
        offset += prefix.end()
        if stream[offset:offset + 1] == b"T":
            header = re.match(rb"T([0-9a-f]+),", stream[offset:])
            if header is None:
                raise ValueError("Invalid public Flight text length")
            offset += header.end() + int(header[1], 16)
            if offset > len(stream):
                raise ValueError("Truncated public Flight text")
            continue
        end = stream.find(b"\n", offset)
        end = len(stream) if end < 0 else end
        body = stream[offset:end]
        offset = end + 1
        if body[:1] in (b"{", b"["):
            try:
                records.append(json.loads(body))
            except ValueError as exc:
                raise ValueError("Invalid public Flight JSON") from exc
    return records


def _product_rows(html):
    stack, count = _payloads(html), 0
    while stack:
        value = stack.pop()
        count += 1
        if count > 100_000:
            raise ValueError("Public page nesting budget exceeded")
        if isinstance(value, dict):
            if isinstance(value.get("name"), str) and isinstance(value.get("slug"), str) and isinstance(value.get("price"), dict):
                yield value
            stack.extend(value.values())
        elif isinstance(value, list):
            stack.extend(value)


def collection_links(html, url, query):
    if urlparse(url).hostname != "itti.com.np":
        return ""
    required, links = interpret(query), {}
    for row in _product_rows(html):
        slug, title = row["slug"], row["name"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,299}", slug):
            continue
        facts = interpret(title, shopper=False)
        if not title_matches(required["title_terms"], title):
            continue
        if required.get("family") and not facts.get("family"):
            continue  # A broad LOQ query must not spend its budget on ThinkPads.
        if classify(required, {**facts, "title": title, "specs": facts})[0] == "incompatible":
            continue
        links[slug] = f'<a href="/product/{slug}">{html_module.escape(title)}</a>'
        if len(links) >= 200:
            break
    # Navigation is also server-rendered in Flight. Use the published destination,
    # never infer a category/search endpoint from a slug or call the blocked API.
    stack, count = _payloads(html), 0
    while stack and count < 100_000:
        value = stack.pop()
        count += 1
        if isinstance(value, dict):
            path, name = value.get("view_all_link"), value.get("name")
            if isinstance(path, str) and isinstance(name, str) and re.fullmatch(r"[a-z0-9][a-z0-9/-]{0,299}", path):
                links[path] = f'<a href="/{path}">{html_module.escape(name)}</a>'
            stack.extend(value.values())
        elif isinstance(value, list):
            stack.extend(value)
    return "".join(links.values())


def _currency(html, row):
    currency = row.get("currency") or row["price"].get("currency")
    if currency is not None:
        if str(currency).upper() != "NPR":
            raise ValueError("Unsupported retailer currency")
        return "NPR"
    soup = BeautifulSoup(html, "html.parser")
    # Current public ITTI pages label money in Nepali rupees and identify the
    # retailer as a Nepal ComputerStore. Require both, rather than guessing from
    # a number or accepting generic 'Rs' alone.
    nepal_store = False
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            node = json.loads(script.get_text())
        except ValueError:
            continue
        if isinstance(node, dict) and node.get("@type") == "ComputerStore":
            address = node.get("address", {})
            nepal_store |= isinstance(address, dict) and address.get("addressCountry") == "NP"
    if not nepal_store or not re.search(r"रु|रू|\bNPR\b", soup.get_text(" ", strip=True)):
        raise ValueError("Missing retailer currency evidence")
    return "NPR"


def parse_product(html, url, checked_at):
    from app.scrapers import parse_jsonld

    parsed = urlparse(url)
    if parsed.hostname != "itti.com.np" or not parsed.path.startswith("/product/"):
        return []
    path = unquote(parsed.path).rstrip("/")
    matches = [row for row in _product_rows(html)
               if path == "/product/" + row["slug"] and row.get("canonical_url")]
    if not matches:
        raise ValueError("Product page identity does not match its URL")
    signatures = {json.dumps({k: row.get(k) for k in ("name", "slug", "sku", "price", "attributes", "variants")}, sort_keys=True) for row in matches}
    if len(signatures) != 1:
        raise ValueError("Conflicting product observations on one page")
    row = matches[0]
    canonical = urlparse(row["canonical_url"])
    if canonical.scheme != "https" or canonical.hostname != parsed.hostname or canonical.username or canonical.password or canonical.port not in (None, 443) or unquote(canonical.path).rstrip("/") != path or canonical.query:
        raise ValueError("Unverified canonical product identity")
    if row.get("attributes") or row.get("variants"):
        raise ValueError("Variant selection is required before comparing this price")
    price = row["price"]
    if not row.get("sku") or price.get("sku") != row["sku"]:
        raise ValueError("Price does not identify the product configuration")
    amount = price.get("selling_price")
    if isinstance(amount, bool) or not isinstance(amount, (float, int)):
        raise ValueError("Missing numeric selected price")
    amount = amount if amount > 0 else None
    availability = {True: "https://schema.org/InStock", False: "https://schema.org/OutOfStock"}.get(price.get("in_stock"), "") if isinstance(price.get("in_stock"), bool) else ""
    facts = interpret(row["name"], shopper=False)
    node = {"@type": "Product", "name": row["name"], "brand": facts.get("brand"),
            "description": row.get("summary") or "", "category": facts.get("category"),
            "offers": {"@type": "Offer", "price": amount,
                       "priceCurrency": _currency(html, row), "availability": availability}}
    payload = json.dumps(node).replace("<", "\\u003c")
    return parse_jsonld('<script type="application/ld+json">' + payload + '</script>', url, checked_at)
