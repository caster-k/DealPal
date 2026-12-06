"""Conservative, deterministic NLP and explainable attribute matching.

No LLM or benchmark claims. Missing facts stay missing, and conflicts veto identity.
This module is independent of the web server and database.
"""

import hashlib
import json
import re
import math
from difflib import SequenceMatcher
from app.capacities import extract_capacities
from app.product_types import (
    ACCESSORY_PATTERNS,
    accessory_type,
    effective_category,
    product_category,
    SAMSUNG_PHONE,
    samsung_family,
    model_identity,
    normalize_model_text,
    primary_title,
)

BRANDS = {
    "msi": "MSI",
    "microsoft": "Microsoft",
    "framework": "Framework",
    "razer": "Razer",
    "gigabyte": "Gigabyte",
    "huawei": "Huawei",
    "lg": "LG",
    "asus": "ASUS",
    "acer": "Acer",
    "lenovo": "Lenovo",
    "hp": "HP",
    "dell": "Dell",
    "apple": "Apple",
    "samsung": "Samsung",
    "xiaomi": "Xiaomi",
    "anker": "Anker",
    "sony": "Sony",
    "logitech": "Logitech",
    "esr": "ESR",
    "nothing": "Nothing",
    "oneplus": "OnePlus",
    "google": "Google",
}
CRITICAL = {
    "laptop": [
        "processor",
        "gpu",
        "ram_gb",
        "memory_layout",
        "storage_gb",
        "storage_type",
        "display_inches",
        "resolution",
        "refresh_hz",
    ],
    "smartphone": [
        "processor",
        "ram_gb",
        "storage_gb",
        "display_inches",
        "resolution",
        "battery_mah",
        "camera_mp",
    ],
    "tablet": ["processor", "ram_gb", "storage_gb", "display_inches", "resolution"],
    "headphones": ["connection", "anc", "battery_hours"],
    "power_bank": ["capacity_mah", "output_watts", "ports"],
    "accessory": ["connection", "accessory_type"],
}
WEIGHTS = {
    "processor": 3,
    "gpu": 4,
    "ram_gb": 2,
    "storage_gb": 2,
    "display_inches": 1,
    "resolution": 1,
    "refresh_hz": 1,
    "battery_mah": 2,
    "camera_mp": 1,
    "anc": 3,
    "connection": 2,
    "battery_hours": 2,
    "capacity_mah": 4,
    "output_watts": 3,
    "ports": 1,
    "accessory_type": 4,
}


class QueryInputError(ValueError):
    pass


def norm(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"[^a-z0-9]+", "", str(value).casefold())


def title_matches(terms: list[str], title: str) -> bool:
    # A model token such as 12 must not match 512GB or the model 13R.
    tokens = set(re.findall(r"[a-z0-9]+", normalize_model_text(model_identity(title)).casefold()))
    features = {"oled", "ips", "touchscreen", "touch"}
    full_tokens = set(re.findall(r"[a-z0-9]+", normalize_model_text(primary_title(title)).casefold()))
    return all(term in (full_tokens if term in features else tokens) for term in terms)


def processor_family(value):
    if not value:
        return None
    # Normalize branding only; never compare CPU performance by string similarity.
    value = re.sub(r"\(\s*\d+(?:\.\d+)?\s*nm\s*\)", "", str(value), flags=re.I)
    value = re.sub(r"^(?:intel|amd)\s+", "", value, flags=re.I)
    value = re.sub(r"\b(?:intel\s+)?core\s+(?=i[3579]\b)", "", value, flags=re.I)
    return norm(
        re.sub(r"\b(?:qualcomm|for galaxy|mobile platform)\b", "", value, flags=re.I)
    )


def processor_matches(requested, observed):
    """A CPU tier query accepts its models, never a different tier or unknown CPU."""
    if not observed:
        return False
    expected, actual = processor_family(requested), processor_family(observed)
    generation = re.fullmatch(r"i([3579])gen(\d{1,2})", expected)
    if generation:
        chip = re.fullmatch(r"i([3579])(\d{4,5})[a-z]*", actual)
        return actual == expected or bool(chip and chip[1] == generation[1]
                                         and int(chip[2][:-3]) == int(generation[2]))
    tier = re.fullmatch(r"(?:intel)?(?:core)?i([3579])", expected)
    if tier:
        return bool(re.fullmatch(r"(?:intel)?(?:core)?i" + tier[1] + r"(?:\d{4,5}[a-z]*)?", actual))
    tier = re.fullmatch(r"(?:amd)?ryzen([3579])", expected)
    if tier:
        return bool(re.fullmatch(r"(?:amd)?ryzen" + tier[1] + r"(?:\d{3,4}[a-z]*)?", actual))
    tier = re.fullmatch(r"(coreultra|core|ryzenai)([3579])", expected)
    if tier:
        return bool(re.fullmatch(re.escape(tier[0]) + r"(?:hx)?(?:\d{3,4}[a-z]*)?", actual))
    return expected == actual


def family_matches(expected, actual, display=None):
    """Family-only queries include their sizes, never another named variant."""
    if norm(expected) == norm(actual):
        return True
    broad = {"vivobook", "zenbook", "thinkpad", "ideapad", "inspiron", "xps", "omen",
             "spectre", "predator", "katana", "cyborg", "yoga", "omnibook", "proart",
             "zephyrus", "legion", "nitro", "swift", "aspire", "modern", "thin",
             "pavilion", "probook", "elitebook", "thinkbook", "vostro", "latitude",
             "envy", "expertbook", "travelmate", "pulse", "sword", "crosshair", "rogstrix"}
    a, b = str(expected).casefold().split(), str(actual).casefold().split()
    if norm(expected) in broad and b[:len(a)] == a:
        return True
    # Intel suffix aliases do not erase sizes or named Pro/Slim variants.
    if norm(expected).startswith(("ideapad", "legion")) and re.search(r"\d$", norm(expected)):
        if norm(actual) == norm(expected) + "i":
            return True
    for stem in ('macbookair', 'macbookpro', 'loq', 'victus'):
        a, b = norm(expected), norm(actual)
        if a == stem and re.fullmatch(stem + r'\d{0,2}', b):
            return True
        size = re.fullmatch(stem + r'(1[345678])', a)
        if size and b == stem and isinstance(display, (int, float)):
            return int(display) == int(size[1])
    return False


def same_laptop_family(reference, candidate):
    return (reference.get('category') == candidate.get('category') == 'laptop'
            and reference.get('brand') and norm(reference['brand']) == norm(candidate.get('brand'))
            and reference.get('family') and candidate.get('family')
            and family_matches(reference['family'], candidate['family'], candidate['specs'].get('display_inches')))


def interpret(query: str, *, shopper: bool = True) -> dict:
    text = normalize_model_text(query).casefold()
    text = re.sub(r"\b(?:intel\s+)?(?:core\s+)?i([3579])[ -]+(\d{4,5}[a-z]*)\b", r"i\1-\2", text)
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    text = re.sub(r"\bpowerbanks?\b", "power bank", text)
    result = {
        "category": None,
        "brand": None,
        "family": None,
        "model_number": None,
        "processor": None,
        "gpu": None,
        "ram_gb": None,
        "storage_gb": None,
        "storage_type": None,
        "display_inches": None,
        "refresh_hz": None,
        "min_price": None,
        "max_price": None,
        "condition": None,
        "gpu_or_better": False,
        "warnings": [],
        "accessory_type": None,
        "capacity_mah": None,
        "output_watts": None,
    }
    # Explicit aliases only: never fuzzy-correct numbers or product variants.
    for typo, corrected in {"samung": "samsung", "samsumg": "samsung"}.items():
        if re.search(r"\b" + typo + r"\b", text):
            text = re.sub(r"\b" + typo + r"\b", corrected, text)
            result["warnings"].append(f"Interpreted '{typo}' as '{corrected}'.")
    brands = [v for k, v in BRANDS.items() if re.search(r"\b" + k + r"\b", text)]
    if len(brands) == 1:
        result["brand"] = brands[0]
    elif len(brands) > 1:
        result["warnings"].append(
            "Multiple brands mentioned; choose a brand filter if needed."
        )
    result["category"] = product_category(text)
    result["accessory_type"] = accessory_type(text)
    capacities, capacity_remainder, capacity_warnings = extract_capacities(
        text, result["category"] in ("smartphone", "tablet"),
        laptop=result["category"] == "laptop",
        shopper=shopper,
    )
    result.update(capacities)
    result["warnings"].extend(capacity_warnings)
    family_text = None
    if result["category"] == "smartphone" and (phone := SAMSUNG_PHONE.search(text)):
        if result["brand"] in (None, "Samsung"):
            result["brand"] = "Samsung"
            result["family"] = samsung_family(phone)
            family_text = phone[0]
    if result["category"] == "accessory":
        # “Samsung” in “cover for Samsung” names the target device, not the maker.
        result["brand"] = None
    for pattern in [
        r"tuf\s*[af]\d{2}",
        r"nitro\s*(?:v\s*)?\d{1,2}\b",
        r"\bloq\b(?:\s*1[45678](?!\d))?",
        r"victus\s*\d{0,2}",
        r"macbook\s+(?:air|pro)(?:\s+1[3456](?![\d.]|\s*gb))?\b",
        r"legion\b(?:\s+(?:pro\s+|slim\s+)?[579]i?\b)?",
        r"(?:pavilion|probook|elitebook|thinkbook|vostro|latitude|envy|expertbook|travelmate|swift|aspire|modern|thin|pulse|sword|crosshair|nitro)\b(?:\s+(?:x360|plus|go|v))?(?:\s+[a-z]?\d{1,4}[a-z]?(?![\w.]))?",
        r"rog\s+strix\b(?:\s+scar)?(?:\s+[g]?\d{1,2}\b)?",
        r"lenovo\s+v1[45]\b",
        r"(?:zenbook|vivobook|ideapad|thinkpad|xps|inspiron|omen|spectre|predator|katana|cyborg|yoga|omnibook|proart|zephyrus)\b(?:\s+(?:slim|gaming|plus|go|helios|neo|transcend|x360|s|pro))*(?:\s+[a-z]?\d{1,4}[a-z]?(?![\w.]))?",
        r"\bdell\s+g1[56]\b",
        r"iphone\s*\d{1,2}(?:\s*(?:pro\s*max|pro|plus|mini|air|e))?\b",
        r"galaxy\s*tab\s*[as]\d{1,2}(?:\s*(?:ultra|plus|fe))?\b",
        r"galaxy\s*[aszmf]\d{1,2}(?:\s*(?:ultra|plus|fe))?\b",
    ]:
        if result["family"]:
            break
        if match := re.search(pattern, capacity_remainder):
            result["family"] = match[0].upper().strip()
            family_text = match[0]
            break
    if result["category"] == "accessory":
        result["family"] = None
    elif result["brand"] is None:
        if re.search(r"\b(?:iphone|ipad|macbook|airpods)\b", text):
            result["brand"] = "Apple"
        elif re.search(r"\bgalaxy\b", text):
            result["brand"] = "Samsung"
    for field, pattern in [
        ("gpu", r"\b(?:rtx|gtx)\s*\d{4}(?:\s*ti)?\b"),
        ("processor", r"\b(?:i[3579]-\d{4,5}[a-z]*|(?:intel\s+)?core\s+(?:ultra\s+)?[3579]\s+\d{3}[a-z]*|(?:amd\s+)?ryzen\s+(?:ai\s+)?[3579]\s+(?:hx\s*)?\d{3,4}[a-z]*|(?:apple\s+)?m[1-9](?:\s+(?:pro|max|ultra))?)\b"),
        ("model_number", r"\b(?:fa\d{3}[a-z]{0,3}|anv\d{2}-\d{2}|15irx\d{1,2})\b"),
    ]:
        matches = re.findall(pattern, text)
        if len(set(matches)) == 1:
            result[field] = re.sub(r"^(?:INTEL|AMD|APPLE)\s+", "", matches[0].upper())
        elif matches:
            result["warnings"].append(
                f"Multiple {field} values; use the filters to resolve them."
            )
    if result["processor"] is None:
        tiers = re.findall(r"\b(?:core\s+(?:ultra\s+)?[3579]|core\s+i[3579]|i[3579]|ryzen\s+(?:ai\s+)?[3579])\b", text)
        if len(set(tiers)) == 1:
            result["processor"] = tiers[0].upper()
    generation_text = None
    if result["category"] == "laptop" and re.fullmatch(r"(?:CORE )?I[3579]", result["processor"] or ""):
        generation = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+gen(?:eration)?\b", text)
        if generation:
            generation_text = generation[0]
            result["processor"] = result["processor"].replace("CORE ", "") + " GEN " + generation[1]
    patterns = {
        "display_inches": r"(\d+(?:\.\d+)?)\s*-?\s*(?:inches|inch|[\"″])",
        "refresh_hz": r"(\d+)\s*hz",
    }
    if result["category"] == "power_bank":
        patterns.update({
            "capacity_mah": r"\b(\d+)\s*m[a]?h\b",
            "output_watts": r"\b(\d+(?:\.\d+)?)\s*w(?:atts?)?\b",
        })
    for field, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if len(set(matches)) == 1:
            result[field] = (
                float(matches[0]) if field in ("display_inches", "output_watts") else int(matches[0])
            )
        elif matches:
            result["warnings"].append(
                f"Conflicting {field} values; no value was assumed."
            )
    bare_display = None
    if result["category"] == "laptop" and result["display_inches"] is None:
        sizes = list(re.finditer(r"\b(1[0-8]\.\d)(?![\w.])", text))
        if len(sizes) == 1:
            bare_display = sizes[0][0]
            result["display_inches"] = float(bare_display)
    for field, prefix in [
        ("max_price", r"(?:under|below|up to|budget(?:\s+under)?)"),
        ("min_price", r"(?:over|above|from)"),
    ]:
        if match := re.search(
            prefix + r"\s*(?:npr|rs\.?|रू)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k\b)?", text
        ):
            result[field] = float(match[1].replace(",", "")) * (1000 if match[2] else 1)
            if not math.isfinite(result[field]):
                raise QueryInputError("The budget is outside the supported numeric range")
    if re.search(r"\b(refurbished|used|new)\b", text):
        result["condition"] = re.search(r"\b(refurbished|used|new)\b", text)[1]
    result["gpu_or_better"] = bool(
        result["gpu"] and re.search(r"or better|at least.*(?:rtx|gtx)", text)
    )
    if result["gpu_or_better"]:
        result["warnings"].append(
            "No benchmark dataset is configured. “Or better” accepts only the named GPU; performance upgrades are not assumed."
        )
    if (
        not any(
            result[k]
            for k in ("category", "brand", "family", "gpu", "ram_gb", "storage_gb")
        )
        and query.strip()
    ):
        result["warnings"].append(
            "Unrecognized terms are searched in product titles. Refine with the structured filters."
        )
    remainder = capacity_remainder
    if generation_text:
        remainder = remainder.replace(generation_text, " ")
        remainder = re.sub(r"\b(?:core\s+)?i[3579]\b", " ", remainder)
    if bare_display:
        remainder = remainder.replace(bare_display, " ")
    if result["family"] and result["family"].startswith("ZEPHYRUS"):
        remainder = re.sub(r"\brog\b", " ", remainder)
    if result["processor"]:
        remainder = re.sub(r"\b(?:intel|amd|apple)\s+(?=" + re.escape(result["processor"].lower()) + r"\b)", "", remainder)
    # Remove overlapping recognized spans together (LOQ 15 and model 15IRX9).
    consumed = []
    if result["family"] and family_text:
        consumed.extend(m.span() for m in re.finditer(re.escape(family_text), remainder))
    for key in ("brand", "model_number", "gpu", "processor"):
        if result.get(key):
            consumed.extend(
                m.span() for m in re.finditer(re.escape(str(result[key]).lower()), remainder)
            )
    chars = list(remainder)
    for start, end in consumed:
        chars[start:end] = " " * (end - start)
    remainder = "".join(chars)
    if result["accessory_type"]:
        remainder = re.sub(ACCESSORY_PATTERNS[result["accessory_type"]], " ", remainder)
    if result["category"] in ("smartphone", "tablet") and result["storage_gb"]:
        remainder = re.sub(r"\b\d+\s*(?:gb|tb)\b(?!\s*(?:ram|memory))", " ", remainder)
    for pattern in (
        r"\d+(?:\.\d+)?\s*(?:tb|gb)\s*(?:ram|memory|ssd|hdd|storage)",
        r"\d+(?:\.\d+)?\s*-?\s*(?:inches|inch|\"|hz)",
        r"(?:under|below|up to|budget(?:\s+under)?|over|above|from)\s*(?:npr|rs\.?)?\s*\d[\d,]*(?:\.\d+)?\s*k?",
    ):
        remainder = re.sub(pattern, " ", remainder)
    if result["category"] == "power_bank":
        remainder = re.sub(r"\b\d+(?:\.\d+)?\s*(?:m[a]?h|w(?:atts?)?)\b", " ", remainder)
    ignored = set(
        "a an the i want need find show me for with and or better at least gaming budget under new used refurbished laptop laptops notebook smartphone smartphones phone phones tablet tablets earbuds earbud headphones headphone headset power bank banks computer accessories accessory price prices cost in nepal best cheap cheapest affordable buy buying purchase please".split()
    )
    result["title_terms"] = [
        word for word in re.findall(r"[a-z0-9]+", remainder) if word not in ignored
    ]
    if result["title_terms"] and any(
        result.get(k) for k in ("category", "brand", "family")
    ):
        result["warnings"].append(
            "Unrecognized model terms are required in matching titles: "
            + ", ".join(result["title_terms"])
        )
    return result


def discovery_query(query: str) -> str:
    """Use laptop identity for retailer navigation; keep full filters for matching."""
    facts = interpret(query)
    if facts["category"] != "laptop":
        return query
    # Interpret already separates specification spans from unrecognized model
    # words. Do not send a comma-separated configuration to literal store search.
    parts = [facts.get("brand"), facts.get("family"), facts.get("model_number"),
             " ".join(facts["title_terms"])]
    if parts[0] and parts[1] and parts[1].casefold().startswith(parts[0].casefold() + " "):
        parts[0] = None
    identity = " ".join(part for part in parts if part)
    return identity if identity else " ".join(part for part in (facts.get("gpu"), "laptop") if part)


def identity_complete(product: dict) -> bool:
    return bool(
        CRITICAL.get(product["category"])
        and product.get("model_number")
        and product.get("condition") not in (None, "unknown")
        and all(
            product.get("specs", {}).get(k) is not None
            for k in CRITICAL.get(product["category"], [])
        )
    )


def identity_key(product: dict, source_url: str) -> str:
    data = {
        k: norm(product.get(k, ""))
        for k in ("brand", "model_number", "category", "condition")
    }
    # All stored specs participate; unknown/partial records never auto-merge across sources.
    data["specs"] = {
        k: norm(v) for k, v in sorted(product["specs"].items()) if v is not None and k not in {"summary", "evidence"}
    }
    if product.get("source_variant"):
        data["source_variant"] = product["source_variant"]
    if not identity_complete(product):
        from app.urls import canonical_listing_url
        data["source"] = canonical_listing_url(source_url)
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def classify(reference: dict, candidate: dict) -> tuple[str, list[str]]:
    category = effective_category(candidate)
    if reference.get("category") and reference["category"] != category:
        return "incompatible", [
            "Different product type; device accessories are not devices."
        ]
    if reference.get("accessory_type") and reference["accessory_type"] != (
        accessory_type(candidate["title"]) or candidate["specs"].get("accessory_type")
    ):
        return "incompatible", ["Different accessory type."]
    missing, conflicts = [], []
    for key in (
        "category",
        "brand",
        "family",
        "model_number",
        "condition",
        *CRITICAL.get(candidate["category"], []),
    ):
        expected = reference.get(key)
        actual = candidate.get(key, candidate.get("specs", {}).get(key))
        if expected is not None:
            if key == 'family' and family_matches(expected, actual, candidate.get('specs', {}).get('display_inches')):
                continue
            if key == 'display_inches' and isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
                # Retailer nominal MacBook sizes are not exact display evidence.
                family = norm(candidate.get('family'))
                pairs = {'macbookair': {(13, 13.3), (13, 13.6), (15, 15.3)},
                         'macbookpro': {(13, 13.3), (14, 14.2), (16, 16.2)}}
                if any(family.startswith(stem) and tuple(sorted((actual, expected))) in sizes for stem, sizes in pairs.items()):
                    missing.append(key)
                    continue
            if (
                key == "family"
                and norm(expected) in ("loq", "victus")
                and re.fullmatch(re.escape(norm(expected)) + r"\d{0,2}", norm(actual))
            ):
                continue  # A family-only laptop query includes its named sizes.
            if key == "family" and norm(actual) in ("loq", "victus"):
                requested_size = re.fullmatch(re.escape(norm(actual)) + r"(1[45678])", norm(expected))
                display = candidate.get("specs", {}).get("display_inches")
                if requested_size and isinstance(display, (int, float)) and int(display) == int(requested_size[1]):
                    continue  # Explicit display evidence can supply an omitted size label.
            if actual is None or actual == "unknown":
                missing.append(key)
            elif key == "processor" and processor_matches(expected, actual):
                continue
            elif norm(expected) != norm(actual):
                conflicts.append(key)
    if conflicts:
        return "incompatible", [f"Different {k.replace('_', ' ')}" for k in conflicts]
    if missing:
        return "possible", [f"Cannot verify {k.replace('_', ' ')}; confirm {reference[k]} on the retailer page." for k in missing]
    if not identity_complete(candidate):
        return "possible", [
            "Incomplete configuration; confirm specifications with the source."
        ]
    if reference.get("model_number") and all(
        reference.get(k) is not None for k in CRITICAL.get(candidate["category"], [])
    ):
        return "verified_exact", ["All critical configuration attributes agree."]
    return "likely", [
        "Matches stated requirements; unspecified attributes still need confirmation."
    ]


def recommendation(
    reference: dict,
    candidate: dict,
    reference_price: float | None = None,
    priority: str = "specs",
) -> dict | None:
    if reference.get("category") != effective_category(candidate):
        return None
    if effective_category(candidate) == "accessory":
        # Compatibility is not inferred from a shared brand or a similar title.
        if not reference.get("compatible_with") or reference.get(
            "compatible_with"
        ) != candidate["specs"].get("compatible_with"):
            return None
        if reference.get("accessory_type") != candidate["specs"].get("accessory_type"):
            return None
    if reference.get("condition") and reference["condition"] != candidate["condition"]:
        return None
    if (
        candidate["category"] != "laptop"
        and reference.get("family")
        and norm(reference.get("family")) == norm(candidate.get("family"))
        and norm(reference.get("brand")) == norm(candidate.get("brand"))
    ):
        return None
    specs = candidate["specs"]
    handset = candidate["category"] in ("smartphone", "tablet")
    price = candidate.get("lowest_listed_price") or candidate.get("lowest_price")
    if handset:
        # Shared battery/storage does not make a midrange device a flagship peer.
        required = ("processor", "ram_gb", "storage_gb", "display_inches")
        if any(reference.get(k) is None or specs.get(k) is None for k in required):
            return None
        if processor_family(reference["processor"]) != processor_family(
            specs["processor"]
        ):
            return None
        if (
            specs["ram_gb"] < reference["ram_gb"]
            or specs["storage_gb"] < reference["storage_gb"]
        ):
            return None
        if abs(specs["display_inches"] - reference["display_inches"]) > 0.6:
            return None
        if (
            not reference_price
            or not price
            or not 0.65 <= price / reference_price <= 1.5
        ):
            return None
    shared = sum(
        reference.get(k) is not None and specs.get(k) is not None
        for k in CRITICAL.get(candidate["category"], [])
    )
    requested = sum(reference.get(k) is not None for k in CRITICAL.get(candidate['category'], []))
    minimum_shared = 1 if same_laptop_family(reference, candidate) and requested == 1 else 2
    if candidate["category"] != "accessory" and shared < minimum_shared:
        return (
            None  # One shared capacity alone does not establish a useful alternative.
        )
    reasons, differences, points, total = [], [], 0.0, 0.0
    for key in CRITICAL.get(candidate["category"], []):
        value = reference.get(key)
        if value is None:
            continue
        weight = WEIGHTS.get(key, 1)
        total += weight
        other = specs.get(key)
        label = key.replace("_", " ")
        if other is None:
            differences.append(f"{label}: unavailable")
        elif norm(value) == norm(other):
            points += weight
            reasons.append(f"Same {label}: {other}")
        elif key == "processor" and candidate["category"] == "laptop" and processor_matches(value, other):
            points += weight
            reasons.append(f"Matches requested processor: {other}")
        elif isinstance(value, (int, float)) and isinstance(other, (int, float)):
            points += (
                weight
                if key in ("ram_gb", "storage_gb") and other >= value
                else weight * min(value, other) / max(value, other)
            )
            differences.append(f"{label}: {other} vs requested {value}")
        elif (
            key == "processor"
            and handset
            and processor_family(value) == processor_family(other)
        ):
            points += weight * 0.85
            reasons.append(
                "Same processor family; vendor tuning and clock speeds may differ."
            )
            differences.append(
                f"Processor version: {other} vs {value}; equal performance is not claimed."
            )
        else:
            points += (
                0
                if key in ("processor", "gpu")
                else weight
                * 0.15
                * SequenceMatcher(None, norm(value), norm(other)).ratio()
            )
            differences.append(
                f"{label}: {other} vs {value}; performance equivalence not verified"
                if key in ("gpu", "processor")
                else f"{label}: {other} vs {value}"
            )
    if total == 0:
        return None
    score = points / total
    if reference_price and price:
        delta = round(price - reference_price, 2)
        differences.append(
            f"NPR {abs(delta):,.0f} {'less' if delta < 0 else 'more'} than reference offer"
            if delta
            else "Same known price as reference offer"
        )
    if priority == "price" and price and reference.get("max_price"):
        score = 0.85 * score + 0.15 * max(0, 1 - price / reference["max_price"])
    if score < (0.70 if handset else 0.30) and not (minimum_shared == 1 and shared == 1):
        return None
    for key in ('brand', 'family', 'model_number'):
        if reference.get(key) and norm(reference[key]) != norm(candidate.get(key)):
            differences.append(f"{key.replace('_', ' ')}: {candidate.get(key) or 'unavailable'} vs requested {reference[key]}")
    if handset:
        reasons.insert(
            0, "Passes processor-family, memory, screen-size and price-range checks."
        )
    return {
        "score": round(score * 100),
        "reasons": reasons or ["Category and available attributes considered."],
        "differences": differences,
        "product": candidate,
    }
