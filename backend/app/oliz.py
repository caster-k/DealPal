"""Oliz's public, server-rendered page data; no private APIs or JavaScript execution."""
import html as html_module
import json
import re
from urllib.parse import urlparse, unquote, quote

from bs4 import BeautifulSoup

from app.understanding import classify, interpret, title_matches


def page_props(html):
    node = BeautifulSoup(html, "html.parser").find("script", id="__NEXT_DATA__")
    if node is None:
        return {}
    data = json.loads(node.get_text())
    props = data.get("props", {}).get("pageProps", {})
    return props if isinstance(props, dict) else {}


def collection_links(html, url, query):
    """Use only product identities in the requested collection, never store config."""
    if not urlparse(url).path.startswith("/collections/"):
        return ""
    rows = page_props(html).get("res", [])
    if not isinstance(rows, list):
        return ""
    required = interpret(query)
    links = []
    for row in rows[:200]:
        if not isinstance(row, dict):
            continue
        title, slug = row.get("name", ""), row.get("slug", "")
        if not isinstance(title, str) or not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9][a-z0-9\-"%]{0,199}', slug):
            continue
        facts = interpret(title, shopper=False)
        if not title_matches(required["title_terms"], title) or classify(required, {**facts, "title": title, "specs": facts})[0] == "incompatible":
            continue
        encoded_slug = quote(unquote(slug), safe="-")
        links.append(f'<a href="/product/{encoded_slug}">{html_module.escape(title)}</a>')
    return "".join(links)


def parse_product(html, url, checked_at):
    from app.scrapers import parse_jsonld

    path = urlparse(url).path.rstrip("/")
    if not path.startswith("/product/"):
        return []
    props = page_props(html)
    row = props.get("res")
    if not isinstance(row, dict) or unquote(path) != "/product/" + str(row.get("slug", "")):
        raise ValueError("Product page identity does not match its URL")
    if row.get("status") != "Active":
        raise ValueError("Product is not an active listing")
    if row.get("has_variants") and not row.get("variants"):
        raise ValueError("Variant selection is required before comparing this price")
    indicator = row.get("currency") or props.get("store", {}).get("customization", {}).get("currency_indicator")
    if str(indicator).strip().casefold().rstrip(".") not in {"npr", "rs", "रु", "रू"}:
        raise ValueError("Unsupported or missing retailer currency")
    variants = row.get("variants")
    if variants:
        if not isinstance(variants, list) or len(variants) > 100:
            raise ValueError("Variant selection is required before comparing this price")
        listings, seen = [], set()
        for variant in variants:
            if not isinstance(variant, dict):
                raise ValueError("Variant selection is required before comparing this price")
            key = variant.get("_id") or variant.get("sku")
            option = variant.get("option_name")
            if not isinstance(key, str) or not key or key in seen or not isinstance(option, str) or not option:
                raise ValueError("Variant identity or selection is ambiguous")
            seen.add(key)
            # Each offer is the explicitly named variant, not the parent's minimum price.
            selected = {**row, "variants": [], "has_variants": False,
                        "name": f"{row['name']} — {option}", "price": variant.get("price"),
                        "quantity": variant.get("quantity", 0), "in_stock": variant.get("in_stock")}
            props_copy = {"props": {"pageProps": {**props, "res": selected}}}
            payload = json.dumps(props_copy).replace("<", "\\u003c")
            listing = parse_product('<script id="__NEXT_DATA__" type="application/json">' + payload + '</script>', url, checked_at)[0]
            listing.source_variant = key
            memory = re.search(r"\|\s*(\d+)GB\s*\|\s*(\d+)(GB|TB)\s*$", option, re.I)
            if memory:
                for field, value in (("ram_gb", int(memory[1])), ("storage_gb", int(memory[2]) * (1024 if memory[3].upper() == "TB" else 1))):
                    original = interpret(row["name"], shopper=False).get(field)
                    if original is not None and original != value:
                        raise ValueError("Conflicting parent and variant specification")
                listing.specs.ram_gb = int(memory[1])
                listing.specs.storage_gb = int(memory[2]) * (1024 if memory[3].upper() == "TB" else 1)
                listing.specs.evidence = (listing.specs.evidence or "") + "; ram_gb, storage_gb: retailer variant options"
            if "/" in option:
                listing.specs.color = option.split("/", 1)[0]
            if gpu := re.search(r"(\d+)-core GPU", option):
                listing.specs.gpu = f"Apple {gpu[1]}-core GPU" if listing.brand == "Apple" else None
            # Validate the assembled variant, including assigned metadata and capacities.
            from app.schemas import ParsedListing
            listing = ParsedListing.model_validate(listing.model_dump())
            listings.append(listing)
        return listings
    description = row.get("description") or ""
    text = BeautifulSoup(str(description), "html.parser").get_text(" ", strip=True)
    properties = []
    output = re.search(r"\b(\d+(?:\.\d+)?)\s*w\s+usb-c\s+output\b", text, re.I)
    if output:
        properties.append({"name": "output_watts", "value": float(output[1])})
    # A zero aggregate quantity does not prove stock at every store or pre-order
    # status. Use explicit stock when present; otherwise keep it unknown.
    availability = ""
    if row.get("in_stock") is True:
        availability = "https://schema.org/InStock"
    elif row.get("in_stock") is False:
        availability = "https://schema.org/OutOfStock"
    elif isinstance(row.get("quantity"), (int, float)) and row["quantity"] > 0:
        availability = "https://schema.org/InStock"
    node = {"@type": "Product", "name": row.get("name"), "brand": row.get("brand"),
            "description": text, "additionalProperty": properties,
            "offers": {"@type": "Offer", "price": row.get("price"), "priceCurrency": "NPR", "availability": availability}}
    # Escape '<' so product descriptions cannot terminate the JSON script wrapper.
    payload = json.dumps(node).replace("<", "\\u003c")
    return parse_jsonld('<script type="application/ld+json">' + payload + '</script>', url, checked_at)
