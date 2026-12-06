"""Conservative listing identity; unknown/variant parameters stay significant."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def canonical_listing_url(url: str) -> str:
    parsed = urlsplit(str(url))
    tracking = {"gad_source", "gad_campaignid", "gbraid", "wbraid", "gclid", "fbclid"}
    # Observed Maxell product search parameters do not select a configuration.
    if parsed.hostname == "www.maxell.com.np" and parsed.path.startswith("/product/"):
        tracking |= {"q"}
    query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
             if k.lower() not in tracking and not k.lower().startswith("utm_")]
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(sorted(query, key=lambda item: item[0])), ""))
