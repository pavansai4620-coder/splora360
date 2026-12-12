import socket
import ssl
import xml.etree.ElementTree as ET
from typing import List, Optional, Tuple
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.core.config import get_settings
from app.core.ssrf import SSRFError, validate_public_url


def inspect_ssl(hostname: str, port: int = 443) -> Tuple[Optional[bool], Optional[str], Optional[str]]:
    """Inspect TLS certificate validity, issuer, and expiry for HTTPS hosts."""
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=5) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                if not cert:
                    return False, None, None
                issuer_parts = []
                for rdn in cert.get("issuer", ()):
                    for k, v in rdn:
                        if k in ("organizationName", "commonName"):
                            issuer_parts.append(v)
                issuer = " / ".join(issuer_parts) if issuer_parts else None
                expires = cert.get("notAfter")
                return True, issuer, expires
    except Exception:
        return False, None, None


def fetch_robots_and_sitemap(base_url: str, respect_robots: bool = True) -> dict:
    """
    Fetch robots.txt and discover sitemap.xml URLs safely with SSRF checks.
    """
    settings = get_settings()
    parsed = urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    robots_url = urljoin(origin, "/robots.txt")

    rp = RobotFileParser()
    robots_found = False
    robots_content = None
    sitemaps: List[str] = []

    try:
        validate_public_url(robots_url)
        with httpx.Client(
            timeout=settings.CRAWLER_REQUEST_TIMEOUT_SEC,
            follow_redirects=True,
            headers={"User-Agent": settings.CRAWLER_USER_AGENT},
        ) as client:
            resp = client.get(robots_url)
            if resp.status_code == 200 and "text" in resp.headers.get("content-type", "text/plain").lower():
                robots_found = True
                robots_content = resp.text[:20000]
                rp.parse(robots_content.splitlines())
                for line in robots_content.splitlines():
                    if line.lower().startswith("sitemap:"):
                        sm = line.split(":", 1)[1].strip()
                        if sm:
                            sitemaps.append(sm)
    except Exception:
        pass

    if not sitemaps:
        sitemaps.append(urljoin(origin, "/sitemap.xml"))

    sitemap_found = False
    sitemap_urls: List[str] = []

    try:
        with httpx.Client(
            timeout=settings.CRAWLER_REQUEST_TIMEOUT_SEC,
            follow_redirects=True,
            headers={"User-Agent": settings.CRAWLER_USER_AGENT},
        ) as client:
            for sm_url in sitemaps[:3]:
                try:
                    validate_public_url(sm_url)
                    sm_resp = client.get(sm_url)
                    if sm_resp.status_code == 200 and "<urlset" in sm_resp.text or "<sitemapindex" in sm_resp.text:
                        sitemap_found = True
                        root = ET.fromstring(sm_resp.text.encode("utf-8", errors="ignore"))
                        for elem in root.iter():
                            if elem.tag.endswith("loc") and elem.text:
                                loc = elem.text.strip()
                                if loc not in sitemap_urls:
                                    sitemap_urls.append(loc)
                                if len(sitemap_urls) >= 500:
                                    break
                except (SSRFError, ET.ParseError, Exception):
                    continue
    except Exception:
        pass

    llms_txt_found = False
    llms_txt_content = None
    llms_url = urljoin(origin, "/llms.txt")
    try:
        validate_public_url(llms_url)
        with httpx.Client(
            timeout=settings.CRAWLER_REQUEST_TIMEOUT_SEC,
            follow_redirects=True,
            headers={"User-Agent": settings.CRAWLER_USER_AGENT},
        ) as client:
            l_resp = client.get(llms_url)
            ctype = l_resp.headers.get("content-type", "").lower()
            if l_resp.status_code == 200 and "text/html" not in ctype and len(l_resp.text.strip()) > 0:
                llms_txt_found = True
                llms_txt_content = l_resp.text[:15000]
    except Exception:
        pass

    def can_fetch(url: str) -> bool:
        if not respect_robots or not robots_found:
            return True
        try:
            return rp.can_fetch(settings.CRAWLER_USER_AGENT, url)
        except Exception:
            return True

    return {
        "robots_found": robots_found,
        "robots_content": robots_content,
        "sitemap_found": sitemap_found,
        "sitemap_urls_count": len(sitemap_urls),
        "sitemap_urls": sitemap_urls,
        "llms_txt_found": llms_txt_found,
        "llms_txt_content": llms_txt_content,
        "can_fetch": can_fetch,
    }
