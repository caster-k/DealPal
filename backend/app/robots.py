"""Robots rules for bounded collection, including wildcards and merged groups.

An unavailable or non-robots response is never treated as permission to crawl.
"""

import math
import re
from fnmatch import translate
from urllib.parse import quote, urlsplit


def normalized_path(value: str) -> str:
    # Decode only ASCII unreserved octets; preserve encoded separators such as %2F.
    def normalize(match):
        char = chr(int(match[0][1:], 16))
        if char.isascii() and (char.isalnum() or char in "-._~"):
            return char
        return match[0].upper()

    return re.sub(r"%[0-9a-fA-F]{2}", normalize, quote(value, safe="/%?=&:;+,$!*'()@~-._"))


class RobotsPolicy:
    def __init__(self, text: str, user_agent: str):
        groups = []
        agents, directives = [], []
        meaningful = False
        recognized = False
        for raw in text.lstrip("\ufeff").splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            meaningful = True
            if "<" in line or ":" not in line:
                raise ValueError("Invalid robots.txt response")
            key, value = (part.strip() for part in line.split(":", 1))
            key = key.lower()
            if key == "user-agent":
                if not value:
                    raise ValueError("Invalid robots.txt user agent")
                recognized = True
                if directives:
                    groups.append((agents, directives))
                    agents, directives = [], []
                agents.append(value.lower())
            elif key in {"allow", "disallow", "crawl-delay", "request-rate"}:
                if not agents:
                    raise ValueError("Robots directive without user agent")
                directives.append((key, value))
            elif key == "sitemap":
                recognized = True  # Sitemaps are not fetched by this collector.
        groups.append((agents, directives))
        if meaningful and not recognized:
            raise ValueError("Invalid robots.txt response")

        token = user_agent.split("/", 1)[0].lower()
        matches = []
        for agents, directives in groups:
            specificity = max(
                (
                    0 if agent == "*" else len(agent)
                    for agent in agents
                    if agent == "*" or agent in token
                ),
                default=-1,
            )
            if specificity >= 0:
                matches.append((specificity, directives))
        best = max((score for score, _ in matches), default=-1)
        self.rules = []
        self.interval = 0.75
        for score, directives in matches:
            if score != best:
                continue
            for key, value in directives:
                if key in {"allow", "disallow"} and value:
                    path = normalized_path(value)
                    anchored = path.endswith("$")
                    pattern = path[:-1] if anchored else path
                    if len(pattern) > 4096 or len(self.rules) >= 10000:
                        raise ValueError("Robots policy exceeds supported rule limits")
                    # Python's glob translation uses atomic groups for interior
                    # stars, avoiding exponential backtracking on hostile rules.
                    # Robots treats '?' and '[' literally, unlike shell globs.
                    glob = pattern.replace("[", "[[]").replace("?", "[?]")
                    regex = translate(glob if anchored else glob + "*")
                    # Percent-encoded sequences each represent one octet.
                    length = len(
                        re.sub(r"%[0-9A-F]{2}", "x", pattern.replace("*", ""))
                    )
                    self.rules.append((length, key == "allow", re.compile(regex)))
                elif key in {"crawl-delay", "request-rate"}:
                    try:
                        if key == "request-rate":
                            requests, seconds = map(float, value.split("/"))
                            if (
                                not math.isfinite(requests)
                                or not math.isfinite(seconds)
                                or requests <= 0
                                or seconds <= 0
                            ):
                                raise ValueError
                            delay = seconds / requests
                        else:
                            delay = float(value)
                        if not math.isfinite(delay) or delay < 0:
                            raise ValueError
                    except (ValueError, ZeroDivisionError) as exc:
                        raise ValueError("Unsupported robots.txt rate directive") from exc
                    self.interval = max(self.interval, delay)
        if self.interval > 60:
            raise ValueError("Robots delay exceeds this interactive job budget")

    def can_fetch(self, url: str) -> bool:
        parsed = urlsplit(url)
        path = normalized_path(
            (parsed.path or "/") + ("?" + parsed.query if parsed.query else "")
        )
        matches = [
            (length, allow) for length, allow, regex in self.rules if regex.match(path)
        ]
        # Longest matching rule wins; Allow wins when specificity is equal.
        return max(matches)[1] if matches else True
