import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

WORD_RE = re.compile(r"\b[a-zA-Z0-9][a-zA-Z0-9'-]*\b")
VOWEL_GROUP_RE = re.compile(r"[aeiouyAEIOUY]+")


NON_HTML_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".zip", ".tar", ".gz", ".rar", ".7z", ".mp4", ".webm", ".mp3", ".wav",
    ".css", ".js", ".mjs", ".map", ".woff", ".woff2", ".ttf", ".eot",
    ".csv", ".xlsx", ".xls", ".doc", ".docx", ".ppt", ".pptx", ".xml", ".json", ".txt",
)


def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", parsed.query, ""))


def canonical_crawl_key(url: str) -> str:
    """Return a deduplication key normalizing www. prefix and trailing slashes."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.rstrip("/") or "/"
    return f"{host}{path}?{parsed.query}" if parsed.query else f"{host}{path}"


def is_non_html_url(url: str) -> bool:
    path = urlparse(url).path.lower()
    return path.endswith(NON_HTML_EXTENSIONS)


def is_html_content_type(content_type: Optional[str]) -> bool:
    if not content_type:
        return True
    ct = content_type.lower()
    return "text/html" in ct or "application/xhtml" in ct


def _estimate_syllables(word: str) -> int:
    groups = VOWEL_GROUP_RE.findall(word)
    count = len(groups)
    if word.lower().endswith("e") and count > 1:
        count -= 1
    return max(1, count)


def compute_readability(text: str) -> Optional[float]:
    """Compute Flesch Reading Ease score on extracted body text."""
    words = WORD_RE.findall(text)
    if len(words) < 30:
        return None
    sentences = max(1, len(re.findall(r"[.!?]+", text)))
    syllables = sum(_estimate_syllables(w) for w in words[:1500])
    sample_words = min(len(words), 1500)
    asl = sample_words / sentences
    asw = syllables / sample_words
    score = 206.835 - (1.015 * asl) - (84.6 * asw)
    return round(max(0.0, min(100.0, score)), 1)


def detect_tech_stack(html: str, headers: Dict[str, str]) -> List[str]:
    """Detect common web frameworks, CDNs, and analytics from observed HTML/headers."""
    tech: set[str] = set()
    lower_html = html.lower()
    server = headers.get("server", "").lower()
    powered = headers.get("x-powered-by", "").lower()

    if "cloudflare" in server or "cf-ray" in headers:
        tech.add("Cloudflare")
    if "nginx" in server:
        tech.add("Nginx")
    if "apache" in server:
        tech.add("Apache")
    if "vercel" in server or "x-vercel-id" in headers:
        tech.add("Vercel")
    if "next.js" in powered or "__next_data__" in lower_html or "/_next/" in lower_html:
        tech.add("Next.js")
    if "wp-content" in lower_html or "wp-includes" in lower_html:
        tech.add("WordPress")
    if "cdn.shopify.com" in lower_html:
        tech.add("Shopify")
    if "data-reactroot" in lower_html or "react" in lower_html and "__react" in lower_html:
        tech.add("React")
    if "data-v-" in lower_html or "__nuxt" in lower_html:
        tech.add("Vue / Nuxt")
    if "googletagmanager.com" in lower_html or "gtag(" in lower_html:
        tech.add("Google Tag Manager / GA")
    if "tailwind" in lower_html:
        tech.add("Tailwind CSS")
    if "bootstrap" in lower_html:
        tech.add("Bootstrap")
    if "application/ld+json" in lower_html:
        tech.add("JSON-LD Structured Data")

    return sorted(tech)


def parse_html_page(
    url: str,
    final_url: str,
    html: str,
    status_code: int,
    headers: Dict[str, str],
    project_domain: str,
) -> Dict[str, Any]:
    """Parse HTML DOM and extract measured SEO, content, link, and technical metrics."""
    soup = BeautifulSoup(html, "lxml")

    html_tag = soup.find("html")
    lang = html_tag.get("lang", "").strip()[:32] if html_tag and html_tag.get("lang") else None

    title_tag = soup.find("title")
    title = title_tag.get_text(" ", strip=True)[:512] if title_tag else None
    title_length = len(title) if title else 0

    meta_desc = None
    meta_robots = None
    has_viewport = False
    has_charset = bool(soup.find("meta", attrs={"charset": True}))
    if not has_charset:
        ct_meta = soup.find("meta", attrs={"http-equiv": re.compile("^content-type$", re.I)})
        if ct_meta and "charset" in str(ct_meta.get("content", "")).lower():
            has_charset = True

    for meta in soup.find_all("meta"):
        name = (meta.get("name") or "").strip().lower()
        prop = (meta.get("property") or "").strip().lower()
        content = (meta.get("content") or "").strip()
        if name == "description" and content and meta_desc is None:
            meta_desc = content
        elif name == "robots" and content:
            meta_robots = content[:255]
        elif name == "viewport" and content:
            has_viewport = True

    meta_desc_length = len(meta_desc) if meta_desc else 0

    canonical_tag = soup.find("link", rel=lambda r: r and "canonical" in [x.lower() for x in (r if isinstance(r, list) else [r])])
    canonical_url = urljoin(final_url, canonical_tag["href"].strip()) if canonical_tag and canonical_tag.get("href") else None

    has_favicon = bool(
        soup.find("link", rel=lambda r: r and any("icon" in x.lower() for x in (r if isinstance(r, list) else [r])))
    )

    hreflang_list = []
    for link in soup.find_all("link", rel=lambda r: r and "alternate" in [x.lower() for x in (r if isinstance(r, list) else [r])]):
        if link.get("hreflang") and link.get("href"):
            hreflang_list.append({"hreflang": link["hreflang"].strip(), "href": urljoin(final_url, link["href"].strip())})

    # Headings structure
    headings: Dict[str, List[str]] = {f"h{i}": [] for i in range(1, 7)}
    for level in range(1, 7):
        for tag in soup.find_all(f"h{level}"):
            txt = tag.get_text(" ", strip=True)
            if txt:
                headings[f"h{level}"].append(txt[:200])

    h1_list = headings["h1"]
    h1_count = len(h1_list)
    h1_text = h1_list[0][:512] if h1_list else None

    # Social & JSON-LD
    og_tags = soup.find_all("meta", attrs={"property": re.compile("^og:", re.I)})
    twitter_tags = soup.find_all("meta", attrs={"name": re.compile("^twitter:", re.I)})
    has_og_tags = len(og_tags) >= 2
    has_twitter_tags = len(twitter_tags) >= 1

    schema_types: List[str] = []
    schema_raw_items: List[Dict[str, Any]] = []
    has_sameas = False
    has_schema_author_or_date = False
    ld_scripts = soup.find_all("script", attrs={"type": re.compile("application/ld\\+json", re.I)})
    for sc in ld_scripts:
        try:
            raw_json = sc.string or sc.get_text()
            if raw_json:
                parsed_ld = json.loads(raw_json)
                items = parsed_ld if isinstance(parsed_ld, list) else [parsed_ld]
                for item in items:
                    if isinstance(item, dict):
                        if item.get("sameAs"):
                            has_sameas = True
                        if item.get("author") or item.get("datePublished") or item.get("dateModified"):
                            has_schema_author_or_date = True
                        if len(schema_raw_items) < 6 and item.get("@type"):
                            schema_raw_items.append(
                                {
                                    "@type": item.get("@type"),
                                    "url": bool(item.get("url")),
                                    "author": bool(item.get("author")),
                                    "datePublished": bool(item.get("datePublished")),
                                }
                            )
                        t = item.get("@type")
                        if isinstance(t, list):
                            schema_types.extend(str(x) for x in t)
                        elif t:
                            schema_types.append(str(t))
                        for g in item.get("@graph", []) if isinstance(item.get("@graph"), list) else []:
                            if isinstance(g, dict):
                                if g.get("sameAs"):
                                    has_sameas = True
                                if g.get("author") or g.get("datePublished") or g.get("dateModified"):
                                    has_schema_author_or_date = True
                                if g.get("@type"):
                                    schema_types.append(str(g["@type"]))
                                    if len(schema_raw_items) < 6:
                                        schema_raw_items.append(
                                            {
                                                "@type": g.get("@type"),
                                                "url": bool(g.get("url")),
                                                "author": bool(g.get("author")),
                                                "datePublished": bool(g.get("datePublished")),
                                            }
                                        )
        except Exception:
            continue

    # Assets
    script_count = len(soup.find_all("script", src=True))
    stylesheet_count = len(
        soup.find_all("link", rel=lambda r: r and "stylesheet" in [x.lower() for x in (r if isinstance(r, list) else [r])])
    )

    # Images & Accessibility media format tracking
    images = soup.find_all("img")
    images_count = len(images)
    images_missing_alt = sum(1 for img in images if not (img.get("alt") or "").strip())
    legacy_images = 0
    modern_images = 0
    for img in images:
        src_val = (img.get("src") or img.get("data-src") or "").split("?")[0].lower()
        if src_val.endswith((".webp", ".avif")):
            modern_images += 1
        elif src_val.endswith((".png", ".jpg", ".jpeg")):
            legacy_images += 1

    # Links extraction & Accessibility checks (before decomposing tags)
    links_extracted: List[Dict[str, Any]] = []
    internal_links_count = 0
    external_links_count = 0
    nofollow_links_count = 0
    generic_anchors = 0
    icon_links_missing_label = 0
    seen_targets: set[str] = set()
    generic_anchor_set = {"click here", "read more", "learn more", "here", "more", "link", "details"}

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        abs_url = urljoin(final_url, href)
        parsed_target = urlparse(abs_url)
        if parsed_target.scheme not in ("http", "https"):
            continue
        norm_target = normalize_url(abs_url)
        target_host = (parsed_target.hostname or "").lower().lstrip("www.")
        base_host = project_domain.lower().lstrip("www.")
        is_internal = target_host == base_host or target_host.endswith(f".{base_host}")

        rel_vals = a.get("rel") or []
        if isinstance(rel_vals, str):
            rel_vals = rel_vals.split()
        is_nofollow = any(r.lower() == "nofollow" for r in rel_vals)
        if is_nofollow:
            nofollow_links_count += 1
        if is_internal:
            internal_links_count += 1
        else:
            external_links_count += 1

        anchor_txt = (a.get_text(" ", strip=True) or "")[:512]
        if anchor_txt and anchor_txt.lower() in generic_anchor_set:
            generic_anchors += 1
        if not anchor_txt and not (a.get("aria-label") or a.get("title") or "").strip():
            # Check if link wraps an image with alt text
            child_img = a.find("img")
            if not (child_img and (child_img.get("alt") or "").strip()):
                icon_links_missing_label += 1

        if norm_target not in seen_targets:
            seen_targets.add(norm_target)
            links_extracted.append(
                {
                    "target_url": norm_target[:1024],
                    "anchor_text": anchor_txt or None,
                    "is_internal": is_internal,
                    "is_nofollow": is_nofollow,
                }
            )

    # AEO / GEO / Accessibility signals captured before decomposing tags
    q_prefix_re = re.compile(r"^(what|how|why|when|where|which|who|can|does|do|is|are|should|will)\b|\?$", re.I)
    question_headings = sum(
        1 for lvl in ("h2", "h3") for txt in headings.get(lvl, []) if q_prefix_re.search(txt.strip())
    )
    list_count = len(soup.find_all(["ul", "ol"]))
    table_count = len(soup.find_all("table"))
    concise_answers = 0
    for p_tag in soup.find_all("p"):
        wc = len(WORD_RE.findall(p_tag.get_text(" ", strip=True)))
        if 30 <= wc <= 85:
            concise_answers += 1

    # Heading hierarchy skips (e.g. h1 -> h3 without h2)
    heading_skips = 0
    prev_lvl = 0
    for h_tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        lvl = int(h_tag.name[1])
        if prev_lvl and lvl - prev_lvl > 1:
            heading_skips += 1
        prev_lvl = lvl

    has_meta_author_or_date = bool(
        soup.find("meta", attrs={"name": re.compile("^(author|article:published_time|date)$", re.I)})
        or soup.find("meta", attrs={"property": re.compile("^article:(published_time|modified_time|author)$", re.I)})
        or soup.find("time")
    )

    # Extract clean visible body text
    for hidden in soup(["script", "style", "noscript", "svg"]):
        hidden.decompose()

    body_text = soup.get_text(" ", strip=True)
    stats_mentions = len(re.findall(r"\b\d+(?:\.\d+)?%|\b20[12]\d\b", body_text))
    words = WORD_RE.findall(body_text)
    word_count = len(words)
    html_bytes = len(html.encode("utf-8", errors="ignore"))
    text_bytes = len(body_text.encode("utf-8", errors="ignore"))
    text_to_html_ratio = round((text_bytes / html_bytes) * 100.0, 2) if html_bytes > 0 else 0.0
    readability_score = compute_readability(body_text)

    lower_headers = {k.lower(): v for k, v in headers.items()}
    security_headers = {
        "strict-transport-security": bool(lower_headers.get("strict-transport-security")),
        "content-security-policy": bool(lower_headers.get("content-security-policy")),
        "x-content-type-options": lower_headers.get("x-content-type-options", ""),
        "x-frame-options": lower_headers.get("x-frame-options", ""),
        "referrer-policy": lower_headers.get("referrer-policy", ""),
    }

    parsed_final = urlparse(final_url)
    return {
        "path": parsed_final.path or "/",
        "status_code": status_code,
        "title": title,
        "title_length": title_length,
        "meta_description": meta_desc,
        "meta_description_length": meta_desc_length,
        "canonical_url": canonical_url[:1024] if canonical_url else None,
        "meta_robots": meta_robots,
        "x_robots_tag": lower_headers.get("x-robots-tag"),
        "lang": lang,
        "has_viewport": has_viewport,
        "has_charset": has_charset,
        "has_favicon": has_favicon,
        "h1_count": h1_count,
        "h1_text": h1_text,
        "headings_json": headings,
        "word_count": word_count,
        "text_to_html_ratio": text_to_html_ratio,
        "readability_score": readability_score,
        "images_count": images_count,
        "images_missing_alt": images_missing_alt,
        "internal_links_count": internal_links_count,
        "external_links_count": external_links_count,
        "nofollow_links_count": nofollow_links_count,
        "has_og_tags": has_og_tags,
        "has_twitter_tags": has_twitter_tags,
        "has_schema_jsonld": len(ld_scripts) > 0,
        "schema_types_json": sorted(set(schema_types)),
        "hreflang_json": hreflang_list,
        "script_count": script_count,
        "stylesheet_count": stylesheet_count,
        "html_bytes": html_bytes,
        "has_compression": lower_headers.get("content-encoding", "").lower() in ("gzip", "br", "deflate", "zstd"),
        "cache_control": lower_headers.get("cache-control"),
        "security_headers_json": security_headers,
        "body_text_sample": body_text[:8000],
        "tech_stack": detect_tech_stack(html, lower_headers),
        "aeo_geo_signals": {
            "question_headings": question_headings,
            "list_count": list_count,
            "table_count": table_count,
            "concise_answers": concise_answers,
            "stats_mentions": stats_mentions,
            "has_author_or_date": has_schema_author_or_date or has_meta_author_or_date,
            "has_sameas": has_sameas,
            "heading_skips": heading_skips,
            "generic_anchors": generic_anchors,
            "icon_links_missing_label": icon_links_missing_label,
            "legacy_images": legacy_images,
            "modern_images": modern_images,
            "schema_raw_items": schema_raw_items,
        },
        "links": links_extracted,
    }
