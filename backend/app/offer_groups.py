"""Comparison views for named handset configurations; source identities stay separate."""

from copy import deepcopy

from app.understanding import norm, processor_family


def listed_price(product: dict) -> float | None:
    prices = [
        o["price"]
        for o in product.get("offers", [])
        if o["price"] is not None
        and o["currency"] == "NPR"
        and o.get("quality") != "superseded"
        and o["availability"] != "out_of_stock"
    ]
    return min(prices) if prices else product.get("lowest_price")


def comparison_key(product: dict):
    specs = product["specs"]
    if (
        product["category"] not in ("smartphone", "tablet")
        or not product.get("family")
        or any(specs.get(k) is None for k in ("ram_gb", "storage_gb"))
    ):
        return ("single", product["id"])
    return (
        product["is_demo"],
        product["category"],
        norm(product["brand"]),
        norm(product["family"]),
        specs["ram_gb"],
        specs["storage_gb"],
        product["condition"],
    )


def compatible(a: dict, b: dict) -> bool:
    if (
        a.get("model_number")
        and b.get("model_number")
        and norm(a["model_number"]) != norm(b["model_number"])
    ):
        return False
    # Unknowns are NOT filled from another retailer. Known conflicts cannot be
    # hidden by putting them in the same comparison group.
    for key in set(a["specs"]) | set(b["specs"]):
        if key in {"summary", "evidence"}:
            continue
        left, right = a["specs"].get(key), b["specs"].get(key)
        if (
            key == "processor"
            and left
            and right
            and processor_family(left) == processor_family(right)
        ):
            continue
        if left is not None and right is not None and norm(left) != norm(right):
            return False
    return True


def group_products(products: list[dict]) -> list[dict]:
    buckets = {}
    for product in sorted(products, key=lambda p: p["id"]):
        groups = buckets.setdefault(comparison_key(product), [])
        group = next(
            (g for g in groups if all(compatible(p, product) for p in g)), None
        )
        if group is None:
            groups.append([product])
        else:
            group.append(product)
    results = []
    for groups in buckets.values():
        for peers in groups:
            # Keep a complete source's specs as the reference, with no invented
            # union of attributes from different retailer configurations.
            representative = min(
                peers,
                key=lambda p: (
                    -sum(v is not None for v in p["specs"].values()),
                    p["id"],
                ),
            )
            product = deepcopy(representative)
            product["source_product_ids"] = [p["id"] for p in peers]
            product["offers"] = [
                dict(
                    o,
                    product_id=p["id"],
                    configuration_title=p["title"],
                    source_specs=p["specs"],
                )
                for p in peers
                for o in p["offers"]
                if o.get("quality") != "superseded"
            ]
            product["offers"].sort(
                key=lambda o: (
                    o["currency"] != "NPR",
                    o["price"] is None,
                    o["price"] if o["price"] is not None else float("inf"),
                    o["retailer"],
                )
            )
            available = [
                o["price"]
                for o in product["offers"]
                if o["currency"] == "NPR"
                and o["price"] is not None
                and o["availability"] == "in_stock"
            ]
            product["lowest_price"] = min(available) if available else None
            product["lowest_listed_price"] = listed_price(product)
            product["comparison_basis"] = (
                "named_configuration" if len(peers) > 1 else "source_identity"
            )
            product["comparison_notes"] = (
                [
                    "Retailers list the same model, RAM and storage. Regional model, color, condition and warranty may be unverified; confirm each listing before buying."
                ]
                if len(peers) > 1
                else []
            )
            for offer in product["offers"]:
                offer["configuration_match"] = product["comparison_basis"]
            results.append(product)
    return results
