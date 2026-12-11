"""Configuration-level check only; the real Meta fetch confirms network reachability."""

from ipaddress import ip_address
from urllib.parse import urlsplit


def public_https(url):
    try:
        p = urlsplit(url)
        host = (p.hostname or "").rstrip(".").lower()
        if p.scheme != "https" or not host or p.username or p.password or host == "localhost":
            return False
        try:
            return ip_address(host).is_global
        except ValueError:
            return "." in host and not host.endswith(
                (".localhost", ".local", ".internal", ".invalid", ".test")
            )
    except ValueError:
        return False
