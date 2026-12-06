"""Conservative WooCommerce product-page parsing; never scan related-item prices.

The DOM contract has regression coverage, but each configured site must still
pass verify_live on the deployment host. HTML drift is an import failure.
"""

import re
from datetime import datetime

from bs4 import BeautifulSoup

from app.schemas import ParsedListing, Specs
from app.understanding import interpret


def parse_magento(html: str, url: str, checked_at: datetime) -> list[ParsedListing]:
    """Observed Magento main-product markup; related cards and old prices excluded."""
    soup = BeautifulSoup(html, "html.parser")
    mains = soup.select(".product-info-main")
    if len(mains) != 1:
        raise ValueError("No usable Magento main product")
    main = mains[0]
    titles = main.select('h1 [itemprop="name"]')
    if len(titles) != 1:
        raise ValueError("No usable Magento product title")
    if main.select('[name^="super_attribute"], [name^="options["], .swatch-attribute'):
        raise ValueError("Variant selection is required before comparing this price")
    boxes = main.select('.product-info-price .price-box[data-product-id]')
    if len(boxes) != 1:
        raise ValueError("No usable Magento offer")
    box = boxes[0]
    prices = box.select('[data-price-type="finalPrice"][data-price-amount]')
    currencies = {node.get("content") for node in box.select('[itemprop="priceCurrency"]')}
    if currencies != {"NPR"}:
        raise ValueError("Missing or conflicting product currency evidence")
    if len(prices) != 1:
        raise ValueError("No usable selected Magento price")
    amount = prices[0]["data-price-amount"]
    for node in box.select('meta[itemprop="price"]'):
        if float(node["content"]) != float(amount):
            raise ValueError("Conflicting Magento price evidence")
    forms = main.select('#product_addtocart_form input[name="product"]')
    if forms and (len(forms) != 1 or forms[0].get("value") != box["data-product-id"]):
        raise ValueError("Product price identity does not match form")
    title = titles[0].get_text(" ", strip=True)
    facts = interpret(title, shopper=False)
    availability = "unknown"
    stock = main.select_one('.stock.available, .stock.unavailable')
    if stock:
        availability = "out_of_stock" if "unavailable" in stock.get("class", []) else "in_stock"
    specs = {key: facts.get(key) for key in Specs.model_fields}
    specs["evidence"] = "main product title"
    return [ParsedListing(title=title, brand=facts.get("brand") or "Unknown",
                          family=facts.get("family"), category=facts.get("category") or "electronics",
                          specs=Specs(**specs), source_url=url,
                          price=float(amount) if float(amount) > 0 else None,
                          currency="NPR", availability=availability, checked_at=checked_at)]


def parse_woocommerce(html: str, url: str, checked_at: datetime) -> list[ParsedListing]:
    soup = BeautifulSoup(html, "html.parser")
    titles = soup.select("h1.product_title")
    summaries = soup.select(".summary.entry-summary")
    if len(titles) != 1 or len(summaries) != 1:
        raise ValueError("Expected one WooCommerce product title and summary")
    title = titles[0].get_text(" ", strip=True)
    summary = summaries[0]
    currency_nodes = soup.select('meta[property="product:price:currency"], meta[itemprop="priceCurrency"]')
    currencies = {node.get("content", "").upper() for node in currency_nodes}
    if currencies and currencies != {"NPR"}:
        raise ValueError("Conflicting or unsupported product currency evidence")
    if not currencies and not re.search(r"\bNPR\b", summary.get_text(" ", strip=True)):
        raise ValueError("Missing product currency evidence; Rs alone is ambiguous")
    extracted = interpret(title, shopper=False)
    if not extracted["category"] or not extracted["brand"]:
        raise ValueError("Product type or manufacturer needs explicit source evidence")
    specs = {k: extracted.get(k) for k in Specs.model_fields}
    # Product-level specification tables only, never descriptions/related cards.
    for row in soup.select("table.woocommerce-product-attributes tr"):
        key, value = row.find("th"), row.find("td")
        if key is None or value is None:
            continue
        key = key.get_text(" ", strip=True).casefold()
        value = value.get_text(" ", strip=True)
        mapping = {
            "processor": "processor",
            "processor model": "processor",
            "graphics": "gpu",
            "graphics card": "gpu",
            "gpu": "gpu",
            "ram": "ram_gb",
            "memory": "ram_gb",
            "storage": "storage_gb",
            "screen size": "display_inches",
            "display size": "display_inches",
            "refresh rate": "refresh_hz",
        }
        field = mapping.get(key)
        if not field:
            continue
        suffix = " RAM" if field == "ram_gb" else ""
        parsed = interpret(value + suffix, shopper=False)
        found = parsed.get(field)
        if found is not None:
            if specs.get(field) is not None and specs[field] != found:
                raise ValueError("Conflicting title and specification table")
            specs[field] = found
            if field == "storage_gb":
                specs["storage_type"] = parsed["storage_type"]
    price = None
    prices = summary.select(".price")
    # Variable products require a selected configuration; a range is not an offer.
    if not summary.select("form.variations_form") and len(prices) == 1:
        price_node = prices[0]
        for old in price_node.select("del"):
            old.decompose()
        amounts = price_node.select(".woocommerce-Price-amount")
        if len(amounts) == 1:
            value = amounts[0].get_text(" ", strip=True)
            if re.search(r"(?:NPR|Rs\.?|र[ुू]|₨)", value, re.I):
                numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", value)
                if len(numbers) == 1 and float(numbers[0].replace(",", "")) > 0:
                    price = float(numbers[0].replace(",", ""))
    stock = summary.select_one(".stock")
    availability = "unknown"
    if stock:
        classes = stock.get("class", [])
        if "out-of-stock" in classes:
            availability = "out_of_stock"
        elif "in-stock" in classes:
            availability = "in_stock"
    return [
        ParsedListing(
            title=title,
            brand=extracted["brand"],
            family=extracted["family"],
            model_number=extracted["model_number"],
            category=extracted["category"],
            specs=Specs(**specs),
            source_url=url,
            price=price,
            currency="NPR",
            availability=availability,
            checked_at=checked_at,
        )
    ]
