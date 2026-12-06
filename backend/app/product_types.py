"""Classify what is sold, independently of device names used for compatibility."""

import re
from html import unescape

# Common retailer/user spellings omit “Galaxy” or put a space inside S 25.
SAMSUNG_PHONE = re.compile(
    r"\b(?:(?:samsung\s+)?galaxy\s+|samsung\s+)?"
    r"(?P<series>[asmf])\s*(?P<number>\d{2})"
    r"(?:\s*(?P<variant>ultra|plus|fe|edge)|(?P<plus>\+))?(?!\w)",
    re.I,
)


def samsung_family(match: re.Match) -> str:
    variant = match["variant"] or ("plus" if match["plus"] else "")
    return f"GALAXY {match['series']}{match['number']}{' ' + variant if variant else ''}".upper()


ACCESSORY_PATTERNS = {
    "screen_protector": r"\b(?:screen[ -]*(?:guards?|protectors?|protection)|tempered[ -]*glass|protective[ -]*films?|privacy[ -]*glass)\b",
    "keyboard_case": r"\b(?:keyboard[ -]*(?:case|folio)|magic[ -]*keyboard|combo[ -]*touch)\b",
    "case": r"\b(?:cases?|covers?|folio|sleeves?|back[ -]*covers?|bumper)\b",
    "charger": r"\b(?:chargers?|power[ -]*adapter)\b",
    "replacement_part": r"\b(?:replacement[ -]*(?:screen|display|battery)|lcd[ -]*(?:screen|display)|digitizer)\b",
    "stylus": r"\b(?:stylus|apple[ -]*pencil)\b",
    "cable": r"\b(?:usb[ -]*cable|charging[ -]*cable)\b",
    "mouse": r"\b(?:mouse|mice)\b",
    "keyboard": r"\bkeyboards?\b",
    "webcam": r"\bwebcams?\b",
}

# Family names describe the product, not a CPU or an accessory feature. Keep
# compound names scoped so ordinary words such as "modern" do not imply laptop.
LAPTOP_PATTERN = (
    r"\b(?:laptops?|notebooks?|tuf|nitro|victus|loq|macbook|ideapad|vivobook|"
    r"zenbook|thinkpad|omnibook|xps|inspiron|latitude|alienware|spectre|envy|omen|"
    r"yoga|legion|zephyrus|proart|cyborg|matebook|rog\s+strix|"
    r"pavilion|probook|elitebook|thinkbook|vostro|expertbook|travelmate|lenovo\s+v1[45]|"
    r"surface\s+(?:laptop|pro)|galaxy\s+book\d*|framework\s+laptop|"
    r"acer\s+(?:swift|aspire|predator)|msi\s+(?:prestige|stealth|raider|vector|modern|thin|katana|pulse|sword|crosshair)|"
    r"dell\s+g1[56]|razer\s+blade|lg\s+gram|gigabyte\s+(?:aero|aorus))\b"
)


def normalize_model_text(text: str) -> str:
    """Normalize harmless aliases without changing model numbers or generations."""
    text = unescape(text).translate(str.maketrans({'“': '"', '”': '"', '″': '"', '–': '-', '—': '-'}))
    text = re.sub(r"\b((?:intel\s+)?(?:core\s+)?i[3579])\s+\d+(?:st|nd|rd|th)\s+gen(?:eration)?\s+(\d{4,5}[a-z]*)\b", r"\1-\2", text, flags=re.I)
    text = re.sub(r"\b(core\s+(?:ultra\s+)?[3579])\s*-\s*(\d{3}[a-z]*)\b", r"\1 \2", text, flags=re.I)
    text = re.sub(r"\bmac[\s-]*book[\s-]*(air|pro)\b", r"macbook \1", text, flags=re.I)
    text = re.sub(r"\bmac\s+book\b", "macbook", text, flags=re.I)
    text = re.sub(r"\btuf[\s-]*(?:gaming[\s-]+)?([af])[\s-]*(\d{2})\b", r"TUF \1\2", text, flags=re.I)
    if re.search(LAPTOP_PATTERN, text, re.I):
        # R7 is a Ryzen tier only in laptop context, not a Canon camera model.
        text = re.sub(r"\b(?:ryzen[\s-]*|r)([3579])\b", r"Ryzen \1", text, flags=re.I)
        text = re.sub(r"\b(Ryzen [3579])[\s-]+(?=\d{3,4}[a-z]*\b)", r"\1 ", text, flags=re.I)
        text = re.sub(r"\bm[\s-]+([1-9])\b", r"M\1", text, flags=re.I)
        text = re.sub(r"\b(rtx|gtx)[\s-]*(\d{4})(?=\b|ti\b)", r"\1 \2", text, flags=re.I)
    return re.sub(r"\b(nitro)\s*v\s*(\d{1,2})\b", r"\1 V \2", text, flags=re.I)


def model_identity(title: str) -> str:
    """Separate a laptop name from a following specification block.

    Accessory words remain in the identity: a 'MacBook Pro case' is still a case.
    Apple M-series chip names remain, since they distinguish MacBook generations.
    """
    text = normalize_model_text(primary_title(title))
    if not re.search(LAPTOP_PATTERN, text, re.I):
        return text
    spec = re.search(
        r"\b(?:intel\s+core|amd\s+ryzen|core\s+(?:ultra\s+)?[3579]\b|"
        r"ryzen\s+(?:ai\s+)?[3579]\b|i[3579][ -]\d{4,5}[a-z]*\b|"
        r"\d+(?:st|nd|rd|th)\s+gen(?:eration)?\b|"
        r"\d+\s*gb\s*(?:ram|(?:lp)?ddr\d)|"
        r"\d+\s*(?:gb|tb)\s*(?:ssd|hdd)|nvidia\s+(?:geforce|rtx))",
        text,
        re.I,
    )
    if spec and re.search(LAPTOP_PATTERN, text[:spec.start()], re.I):
        text = text[:spec.start()].rstrip(" ([|,–—-")
    return text


def primary_title(title: str) -> str:
    # A device with an explicitly free gift is still a device. Do not inspect
    # arbitrary description text: it often mentions unrelated accessories.
    return re.split(
        r"\b(?:with\s+free|includes?\s+(?:a\s+)?free|plus\s+free)\b|\+\s*free\b",
        title,
        maxsplit=1,
        flags=re.I,
    )[0]


def accessory_type(title: str) -> str | None:
    text = normalize_model_text(primary_title(title))
    laptop = re.search(LAPTOP_PATTERN, text, re.I)
    for kind, pattern in ACCESSORY_PATTERNS.items():
        for match in re.finditer(pattern, text, re.I):
            # A built-in feature after a laptop identity is not the item sold.
            # "Backlit keyboard for HP OmniBook" still matches: keyboard comes first.
            if kind in ("keyboard", "webcam") and laptop and laptop.start() < match.start():
                prefix = text[:match.start()]
                if re.search(r"\b(?:backlit|back-lit|rgb|illuminated|built-in|integrated)\s*$", prefix, re.I):
                    if not re.search(r"\breplacement\b", text, re.I):
                        continue
            return kind
    return None


def product_category(title: str) -> str | None:
    text = normalize_model_text(primary_title(title))
    if accessory_type(text):
        return "accessory"
    if re.search(r"\b(?:desktop|mini[- ]?pc|all[- ]in[- ]one)\b", text, re.I):
        return "electronics"
    if re.search(r"\bmonitors?\b", model_identity(text), re.I):
        return "electronics"
    for category, pattern in (
        ("headphones", r"\b(?:earbuds?|headphones?|headsets?|earphones?|airpods?)\b"),
        ("power_bank", r"\bpower\s*banks?\b"),
        ("tablet", r"\b(?:tablets?|ipad|(?:galaxy|samsung)\s+tab|redmi\s+pad)\b"),
        (
            "laptop",
            LAPTOP_PATTERN,
        ),
        (
            "smartphone",
            r"\b(?:smartphones?|phones?|iphone|(?:galaxy|samsung)\s*[aszmf]\d+|a(?:[1-7][0-9])|pixel\s*\d+|oneplus\s*\d+|redmi\s+(?:note\s*)?\d+)\b",
        ),
        ("electronics", r"\b(?:speakers?|monitors?|televisions?|tv|cameras?|routers?|printers?|projectors?|drones?|smartwatches?)\b"),
    ):
        if re.search(pattern, text, re.I):
            return category
    if SAMSUNG_PHONE.search(text):
        return "smartphone"
    return None


def effective_category(product: dict) -> str:
    # A final guard also protects catalog rows imported before classification was fixed.
    return product_category(product["title"]) or product["category"]
