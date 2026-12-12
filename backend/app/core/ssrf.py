import ipaddress
import socket
from typing import Tuple
from urllib.parse import urlparse

from app.core.config import get_settings

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata.google.internal",
    "169.254.169.254",
}


class SSRFError(Exception):
    """Raised when a URL fails SSRF or scheme validation."""


def _is_blocked_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_public_url(raw_url: str, resolve_dns: bool = True) -> Tuple[str, str]:
    """
    Validate that a URL uses http/https, has a valid hostname, and does not
    resolve to private, loopback, link-local, or reserved IP ranges (SSRF protection).

    Returns (normalized_url, hostname).
    """
    settings = get_settings()
    url = raw_url.strip()
    if not url:
        raise SSRFError("URL cannot be empty.")

    if "://" not in url:
        url = f"https://{url}"

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise SSRFError(f"Unsupported URL scheme '{parsed.scheme}'. Only http and https are allowed.")

    if not parsed.netloc or not parsed.hostname:
        raise SSRFError("URL must contain a valid hostname.")

    if parsed.username or parsed.password:
        raise SSRFError("URLs containing embedded credentials are not allowed.")

    hostname = parsed.hostname.lower().rstrip(".")
    if not settings.ALLOW_PRIVATE_NETWORK_CRAWLS:
        if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
            raise SSRFError(f"Hostname '{hostname}' is blocked by SSRF policy.")

        # Direct IP literal check
        ip_literal = None
        try:
            ip_literal = ipaddress.ip_address(hostname)
        except ValueError:
            ip_literal = None
        if ip_literal is not None and _is_blocked_ip(str(ip_literal)):
            raise SSRFError(f"IP address '{hostname}' is in a restricted network range.")

        if resolve_dns:
            try:
                addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            except socket.gaierror as exc:
                raise SSRFError(f"Unable to resolve hostname '{hostname}': {exc}") from exc

            for entry in addr_info:
                ip_addr = entry[4][0]
                if _is_blocked_ip(ip_addr):
                    raise SSRFError(
                        f"Hostname '{hostname}' resolves to restricted IP '{ip_addr}'."
                    )

    normalized_path = parsed.path or "/"
    normalized_url = f"{parsed.scheme}://{parsed.netloc}{normalized_path}"
    if parsed.query:
        normalized_url += f"?{parsed.query}"
    return normalized_url, hostname
