import math
import re
from dataclasses import dataclass
from typing import Dict, List, Tuple
from urllib.parse import unquote, urlsplit

from ..config import settings

MODEL_NAME = "rantchit-lexical-url-risk"
MODEL_VERSION = "1.0.0"
DISCLOSURE = "AI-generated assessment from a local lexical model; it may be wrong. Verify before opening."
DISABLED_DISCLOSURE = "Local AI scanning is disabled by the operator; no assessment was generated."

_WEIGHTS: Dict[str, float] = {
    "http_scheme": 2.5,
    "host_is_ip": 4.0,
    "punycode_host": 3.0,
    "high_host_entropy": 1.2,
    "high_path_entropy": 1.0,
    "excessive_subdomains": 1.0,
    "many_hyphens": 1.4,
    "numeric_host": 0.8,
    "long_url": 0.8,
    "encoded_path": 1.0,
    "suspicious_keywords": 0.6,
    "brand_mismatch": 2.2,
    "shortener_target": 2.0,
    "high_abuse_tld": 1.2,
}

_SUSPICIOUS = (
    "login", "verify", "secure", "account", "password", "wallet",
    "claim", "urgent", "reset", "free", "bonus", "support",
)
_BRANDS = ("paypal", "google", "microsoft", "apple", "amazon", "bank", "netflix", "instagram")
_HIGH_ABUSE_TLDS = {"tk", "ml", "ga", "cf", "gq", "top", "xyz", "click", "country", "stream"}
_SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "ow.ly", "cutt.ly", "rebrand.ly"}


@dataclass(frozen=True)
class RiskAssessment:
    label: str
    score: int
    engine: str
    version: str
    reasons: Tuple[str, ...]
    disclosure: str


def _entropy(value: str) -> float:
    if not value:
        return 0.0
    counts: Dict[str, int] = {}
    for char in value:
        counts[char] = counts.get(char, 0) + 1
    total = float(len(value))
    return -sum((n / total) * math.log2(n / total) for n in counts.values())


def assess_target(url: str) -> RiskAssessment:
    if not settings.LINK_AI_ENABLED:
        return RiskAssessment(
            label="not_scanned",
            score=0,
            engine="disabled",
            version=MODEL_VERSION,
            reasons=("Local AI scanning is disabled by the operator.",),
            disclosure=DISABLED_DISCLOSURE,
        )

    try:
        parts = urlsplit(url)
    except ValueError:
        parts = None
    host = ((parts.hostname if parts else None) or "").lower().rstrip(".")
    path = (parts.path if parts else "") or ""
    query = (parts.query if parts else "") or ""
    scheme = (parts.scheme if parts else "").lower()
    decoded = unquote(f"{path} {query}").lower()

    features: Dict[str, float] = {}
    reasons: List[str] = []

    if scheme == "http":
        features["http_scheme"] = 1.0
        reasons.append("insecure HTTP scheme")
    if re.fullmatch(r"[0-9.]+|\[[0-9a-f:]+\]", host):
        features["host_is_ip"] = 1.0
        reasons.append("IP-address host")
    if host.startswith("xn--") or ".xn--" in host:
        features["punycode_host"] = 1.0
        reasons.append("internationalised/punycode host")
    if len(host) > 12 and _entropy(host.replace(".", "")) > 3.4:
        features["high_host_entropy"] = 1.0
        reasons.append("high-entropy host name")
    if len(path) > 24 and _entropy(path) > 4.0:
        features["high_path_entropy"] = 1.0
        reasons.append("high-entropy path")
    if host.count(".") >= 4:
        features["excessive_subdomains"] = 1.0
        reasons.append("many subdomains")
    if host.count("-") >= 4:
        features["many_hyphens"] = 1.0
        reasons.append("hyphen-heavy host name")
    if re.search(r"\d", host):
        features["numeric_host"] = 1.0
        reasons.append("digits in host name")
    if len(url) > 180:
        features["long_url"] = 1.0
        reasons.append("unusually long URL")
    if path.count("%") > 3:
        features["encoded_path"] = 1.0
        reasons.append("percent-encoded path")

    keywords = sorted({word for word in _SUSPICIOUS if word in decoded})
    if keywords:
        features["suspicious_keywords"] = min(2, len(keywords)) / 2
        reasons.append("credential/urgency words: " + ", ".join(keywords[:3]))

    brand_hits = sorted({brand for brand in _BRANDS if brand in decoded})
    mismatched = [brand for brand in brand_hits if brand not in host]
    if mismatched:
        features["brand_mismatch"] = 1.0
        reasons.append("brand name outside host: " + ", ".join(mismatched[:3]))

    if host in _SHORTENERS:
        features["shortener_target"] = 1.0
        reasons.append("another URL shortener as target")

    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    if tld in _HIGH_ABUSE_TLDS:
        features["high_abuse_tld"] = 1.0
        reasons.append("frequently abused top-level domain")

    raw_score = -2.2 + sum(_WEIGHTS[name] * value for name, value in features.items())
    probability = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, raw_score))))
    score = int(round(probability * 100))
    label = "low" if score < 30 else ("medium" if score < 70 else "high")
    if not reasons:
        reasons.append("no high-risk lexical signals detected")

    return RiskAssessment(
        label=label,
        score=score,
        engine=MODEL_NAME,
        version=MODEL_VERSION,
        reasons=tuple(reasons[:6]),
        disclosure=DISCLOSURE,
    )
