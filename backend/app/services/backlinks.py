import csv
import io
from collections import Counter, defaultdict
from typing import Any, Dict, List
from urllib.parse import urlparse

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import BacklinkRecord, CrawlJob, CrawledPage, PageLink


def build_internal_link_graph(db: Session, project_id: int) -> Dict[str, Any]:
    """
    Compute internal link graph, anchor text distribution, outbound external
    domains, and iterative internal PageRank equity from the latest completed crawl.
    """
    latest_crawl = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project_id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at))
        .limit(1)
    )
    if not latest_crawl:
        return {
            "has_crawl": False,
            "nodes": [],
            "edges": [],
            "outbound_domains": [],
            "top_anchors": [],
        }

    pages = db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest_crawl.id)).all()
    links = db.scalars(select(PageLink).where(PageLink.crawl_job_id == latest_crawl.id)).all()

    page_urls = {p.final_url.rstrip("/"): p for p in pages}
    internal_edges = []
    outbound_domains: Counter = Counter()
    anchors: Counter = Counter()
    inbound_map: defaultdict[str, int] = defaultdict(int)
    outbound_map: defaultdict[str, List[str]] = defaultdict(list)

    for lnk in links:
        if lnk.anchor_text:
            anchors[lnk.anchor_text.strip()[:80]] += 1
        src = lnk.source_url.rstrip("/")
        tgt = lnk.target_url.rstrip("/")
        if lnk.is_internal:
            if tgt in page_urls and src in page_urls and src != tgt:
                internal_edges.append({"source": src, "target": tgt, "anchor": lnk.anchor_text or ""})
                inbound_map[tgt] += 1
                outbound_map[src].append(tgt)
        else:
            host = (urlparse(lnk.target_url).hostname or "").lower()
            if host:
                outbound_domains[host] += 1

    # Simple 15-iteration PageRank on crawled internal nodes
    node_keys = list(page_urls.keys())
    n = max(1, len(node_keys))
    ranks = {u: 1.0 / n for u in node_keys}
    damping = 0.85
    for _ in range(15):
        new_ranks = {u: (1.0 - damping) / n for u in node_keys}
        for u in node_keys:
            outs = outbound_map.get(u, [])
            if outs:
                share = damping * ranks[u] / len(outs)
                for v in outs:
                    if v in new_ranks:
                        new_ranks[v] += share
            else:
                # Sink distributes evenly
                sink_share = damping * ranks[u] / n
                for v in node_keys:
                    new_ranks[v] += sink_share
        ranks = new_ranks

    max_rank = max(ranks.values()) if ranks else 1.0
    nodes = [
        {
            "id": url,
            "path": p.path,
            "title": p.title or p.path,
            "status_code": p.status_code,
            "inbound_count": inbound_map.get(url, 0),
            "internal_equity": round((ranks[url] / max_rank) * 100.0, 1) if max_rank > 0 else 0.0,
        }
        for url, p in page_urls.items()
    ]
    nodes.sort(key=lambda x: x["internal_equity"], reverse=True)

    return {
        "has_crawl": True,
        "crawl_id": latest_crawl.id,
        "nodes": nodes[:50],
        "edges": internal_edges[:120],
        "outbound_domains": [{"domain": d, "count": c} for d, c in outbound_domains.most_common(20)],
        "top_anchors": [{"anchor": a, "count": c} for a, c in anchors.most_common(20)],
    }


def import_backlinks_csv(db: Session, project_id: int, csv_bytes: bytes) -> int:
    """
    Import real backlinks from a CSV file (GSC External Links, Bing Webmaster,
    or custom CSV with columns: source_url, target_url, anchor_text, rel_type).
    """
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or missing headers.")

    norm_fields = {f.strip().lower(): f for f in reader.fieldnames}
    src_col = norm_fields.get("source_url") or norm_fields.get("source") or norm_fields.get("referring page") or norm_fields.get("url")
    tgt_col = norm_fields.get("target_url") or norm_fields.get("target") or norm_fields.get("destination")
    anc_col = norm_fields.get("anchor_text") or norm_fields.get("anchor")
    rel_col = norm_fields.get("rel_type") or norm_fields.get("rel") or norm_fields.get("type")

    if not src_col:
        raise ValueError("CSV must contain a 'source_url' (or 'source' / 'url') column.")

    inserted = 0
    for row in reader:
        src_url = (row.get(src_col) or "").strip()
        if not src_url:
            continue
        parsed_src = urlparse(src_url if "://" in src_url else f"https://{src_url}")
        src_domain = (parsed_src.hostname or src_url).lower()
        tgt_url = (row.get(tgt_col) or "/").strip() if tgt_col else "/"
        anchor = (row.get(anc_col) or "").strip()[:512] if anc_col else None
        rel_val = (row.get(rel_col) or "follow").strip().lower()[:40] if rel_col else "follow"

        db.add(
            BacklinkRecord(
                project_id=project_id,
                source_url=src_url[:1024],
                source_domain=src_domain[:255],
                target_url=tgt_url[:1024],
                anchor_text=anchor or None,
                rel_type=rel_val,
                source_type="user_import",
                is_nofollow="nofollow" in rel_val,
            )
        )
        inserted += 1
        if inserted >= 2000:
            break

    db.commit()
    return inserted
