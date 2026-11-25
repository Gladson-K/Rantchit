import ipaddress
import re
from typing import Tuple
from urllib.parse import parse_qsl, urlsplit, urlunsplit

from ..config import settings

HEX_64_REGEX = re.compile(r"^[0-9a-fA-F]{64}$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
_SENSITIVE_QUERY_KEYS = {
    "token", "access_token", "refresh_token", "api_key", "apikey", "key",
    "password", "passwd", "secret", "sig", "signature", "auth", "authorization",
    "session",
}


def is_valid_sha256_hex(value: str) -> bool:
    """Checks if input string is a valid 64-character SHA-256 hex string."""
    if not isinstance(value, str):
        return False
    return bool(HEX_64_REGEX.match(value.strip()))


def normalize_link_target(raw_url: str) -> Tuple[str, bool]:
    if not isinstance(raw_url, str):
        raise ValueError("Invalid URL")
    value = raw_url.strip()
    if not value or len(value) > settings.LINK_MAX_URL_BYTES:
        raise ValueError("URL is too long")
    if _CONTROL_RE.search(value):
        raise ValueError("URL contains control characters")
    try:
        parts = urlsplit(value)
        _ = parts.port
    except ValueError:
        raise ValueError("URL is malformed")
    allowed_schemes = {"https"} | ({"http"} if settings.LINKS_ALLOW_HTTP else set())
    if parts.scheme.lower() not in allowed_schemes or not parts.netloc:
        raise ValueError("Only absolute HTTPS links are allowed")
    if parts.username or parts.password:
        raise ValueError("Credentials in URLs are not allowed")
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError("URL has no host")
    if not settings.LINKS_ALLOW_PRIVATE_HOSTS:
        if host in {"localhost", "127.0.0.1", "::1"} or host.endswith((".localhost", ".local", ".internal")):
            raise ValueError("Local or internal hosts are not allowed")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and (address.is_global is False or address.is_loopback or address.is_private):
            raise ValueError("IP address hosts are not allowed")
    if any(key.lower() in _SENSITIVE_QUERY_KEYS for key, _ in parse_qsl(parts.query, keep_blank_values=True)):
        raise ValueError("URLs with credential-bearing query parameters are not allowed")
    fragment_removed = bool(parts.fragment)
    netloc = parts.netloc
    if parts.port is not None:
        port = parts.port
        if port not in (80, 443) and not settings.LINKS_ALLOW_PRIVATE_HOSTS:
            raise ValueError("Non-standard ports are not allowed")
        netloc = f"{host}:{port}"
    else:
        netloc = host
    normalized = urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", parts.query, ""))
    if len(normalized.encode("utf-8")) > settings.LINK_MAX_URL_BYTES:
        raise ValueError("URL is too long")
    return normalized, fragment_removed
