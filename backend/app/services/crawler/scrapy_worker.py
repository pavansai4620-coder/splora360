"""Standalone Scrapy spider worker invoked by Splora360 when engine='scrapy'."""
import json
import sys
import time
from urllib.parse import urljoin, urlparse

import scrapy
from scrapy.crawler import CrawlerProcess


class SploraScrapySpider(scrapy.Spider):
    name = "splora360_spider"

    def __init__(self, start_url: str, allowed_domain: str, max_pages: int, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_urls = [start_url]
        self.allowed_domains = [allowed_domain, f"www.{allowed_domain}".lstrip("www.")]
        self.base_domain = allowed_domain.lower().lstrip("www.")
        self.max_pages = max_pages
        self.crawled_count = 0

    def parse(self, response):
        if self.crawled_count >= self.max_pages:
            return
        self.crawled_count += 1

        content_type = response.headers.get(b"Content-Type", b"").decode("latin1", errors="ignore")
        headers_dict = {
            k.decode("latin1", errors="ignore").lower(): v.decode("latin1", errors="ignore")
            for k, v in response.headers.items()
        }
        item = {
            "url": response.request.url,
            "final_url": response.url,
            "status_code": response.status,
            "content_type": content_type[:120],
            "headers": headers_dict,
            "html": response.text if "html" in content_type.lower() or not content_type else "",
            "ttfb_ms": round(response.meta.get("download_latency", 0.0) * 1000.0, 2),
            "response_time_ms": round(response.meta.get("download_latency", 0.0) * 1000.0, 2),
            "depth": int(response.meta.get("depth", 0)),
            "redirect_chain": [],
        }
        print(json.dumps(item), flush=True)

        if self.crawled_count < self.max_pages and item["html"]:
            for href in response.css("a::attr(href)").getall():
                if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue
                next_url = urljoin(response.url, href.strip())
                parsed = urlparse(next_url)
                if parsed.scheme in ("http", "https"):
                    host = (parsed.hostname or "").lower().lstrip("www.")
                    path_lower = parsed.path.lower()
                    if path_lower.endswith((".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip", ".mp4", ".css", ".js", ".csv", ".xlsx", ".xml", ".json")):
                        continue
                    if host == self.base_domain or host.endswith(f".{self.base_domain}"):
                        yield response.follow(next_url, callback=self.parse)


def main():
    cfg = json.loads(sys.argv[1])
    process = CrawlerProcess(
        settings={
            "LOG_ENABLED": False,
            "ROBOTSTXT_OBEY": cfg.get("respect_robots", True),
            "DEPTH_LIMIT": cfg.get("max_depth", 3),
            "DOWNLOAD_DELAY": cfg.get("crawl_delay_sec", 0.2),
            "DOWNLOAD_TIMEOUT": 15,
            "CLOSESPIDER_PAGECOUNT": cfg.get("max_pages", 30),
            "USER_AGENT": "Splora360Bot/1.0 (+https://splora360.local/bot)",
        }
    )
    process.crawl(
        SploraScrapySpider,
        start_url=cfg["start_url"],
        allowed_domain=cfg["allowed_domain"],
        max_pages=cfg.get("max_pages", 30),
    )
    process.start()


if __name__ == "__main__":
    main()
