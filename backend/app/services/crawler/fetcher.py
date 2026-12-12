import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.core.ssrf import SSRFError, validate_public_url


def fetch_page_httpx(url: str) -> Dict[str, Any]:
    """
    Fetch a URL using httpx with hop-by-hop SSRF validation, TTFB timing,
    and size limits.
    """
    settings = get_settings()
    validate_public_url(url)

    redirect_chain: List[Dict[str, Any]] = []
    current_url = url
    max_redirects = 5
    start_total = time.perf_counter()

    with httpx.Client(
        timeout=settings.CRAWLER_REQUEST_TIMEOUT_SEC,
        follow_redirects=False,
        headers={"User-Agent": settings.CRAWLER_USER_AGENT, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
    ) as client:
        for _ in range(max_redirects + 1):
            validate_public_url(current_url)
            hop_start = time.perf_counter()
            with client.stream("GET", current_url) as resp:
                ttfb_ms = round((time.perf_counter() - hop_start) * 1000.0, 2)
                if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("location"):
                    location = resp.headers["location"]
                    next_url = str(httpx.URL(current_url).join(location))
                    redirect_chain.append({"url": current_url, "status": resp.status_code, "location": next_url})
                    current_url = next_url
                    continue

                content_type = resp.headers.get("content-type", "")
                chunks: List[bytes] = []
                total_bytes = 0
                if "text/html" in content_type.lower() or "application/xhtml" in content_type.lower() or not content_type:
                    for chunk in resp.iter_bytes():
                        total_bytes += len(chunk)
                        if total_bytes > settings.CRAWLER_MAX_RESPONSE_BYTES:
                            break
                        chunks.append(chunk)
                raw_bytes = b"".join(chunks)
                encoding = resp.encoding or "utf-8"
                html = raw_bytes.decode(encoding, errors="replace")
                total_ms = round((time.perf_counter() - start_total) * 1000.0, 2)

                return {
                    "url": url,
                    "final_url": str(resp.url),
                    "status_code": resp.status_code,
                    "content_type": content_type[:120],
                    "headers": dict(resp.headers),
                    "html": html,
                    "ttfb_ms": ttfb_ms,
                    "response_time_ms": total_ms,
                    "redirect_chain": redirect_chain,
                }

    raise SSRFError("Exceeded maximum redirect limit (5 hops).")


def fetch_page_playwright(url: str) -> Dict[str, Any]:
    """
    Render a JS-heavy page using Playwright Chromium if installed.
    Falls back cleanly with an informative error if Chromium binary is unavailable.
    """
    settings = get_settings()
    validate_public_url(url)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright package is not installed.") from exc

    start = time.perf_counter()
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:
            raise RuntimeError(
                f"Playwright Chromium browser binary is not installed or failed to launch: {exc}. "
                "Run 'playwright install chromium' or switch engine to 'httpx_bs4'."
            ) from exc
        try:
            context = browser.new_context(user_agent=settings.CRAWLER_USER_AGENT)
            page = context.new_page()

            def _route_guard(route):
                try:
                    req_url = route.request.url
                    parsed = urlparse(req_url)
                    if parsed.scheme in ("http", "https"):
                        validate_public_url(req_url, resolve_dns=False)
                    route.continue_()
                except SSRFError:
                    route.abort()

            page.route("**/*", _route_guard)
            response = page.goto(
                url,
                wait_until="networkidle",
                timeout=settings.CRAWLER_REQUEST_TIMEOUT_SEC * 1000,
            )
            html = page.content()
            total_ms = round((time.perf_counter() - start) * 1000.0, 2)
            status_code = response.status if response else 200
            headers = dict(response.headers) if response else {}
            final_url = page.url
            return {
                "url": url,
                "final_url": final_url,
                "status_code": status_code,
                "content_type": headers.get("content-type", "text/html")[:120],
                "headers": headers,
                "html": html,
                "ttfb_ms": None,
                "response_time_ms": total_ms,
                "redirect_chain": [],
            }
        finally:
            browser.close()


def run_scrapy_crawl(
    start_url: str,
    allowed_domain: str,
    max_pages: int,
    max_depth: int,
    respect_robots: bool,
    crawl_delay_ms: int,
) -> List[Dict[str, Any]]:
    """
    Execute a real Scrapy spider in an isolated subprocess to avoid Twisted
    reactor conflicts inside FastAPI's async process.
    """
    validate_public_url(start_url)
    worker_path = Path(__file__).with_name("scrapy_worker.py")
    payload = {
        "start_url": start_url,
        "allowed_domain": allowed_domain,
        "max_pages": max_pages,
        "max_depth": max_depth,
        "respect_robots": respect_robots,
        "crawl_delay_sec": round(crawl_delay_ms / 1000.0, 2),
    }
    proc = subprocess.run(
        [sys.executable, str(worker_path), json.dumps(payload)],
        capture_output=True,
        text=True,
        timeout=max(60, max_pages * 4),
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Scrapy worker failed: {proc.stderr[-500:]}")

    results: List[Dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                results.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return results
