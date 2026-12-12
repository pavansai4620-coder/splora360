from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CrawlJob(Base):
    __tablename__ = "crawl_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(30), default="queued", nullable=False, index=True)
    engine: Mapped[str] = mapped_column(String(30), default="httpx_bs4", nullable=False)
    pages_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pages_crawled: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Site-level measured discovery signals
    robots_txt_found: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    robots_txt_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sitemap_found: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    sitemap_urls_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sitemap_urls_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    ssl_valid: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    ssl_issuer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ssl_expires_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tech_stack_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    llms_txt_found: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    llms_txt_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_bots_policy_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    crawl_log_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # 5-pillar weighted scores + AEO / GEO / E-E-A-T (0-100)
    overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    technical_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    content_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    performance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    links_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    indexability_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    aeo_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    geo_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eeat_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("Project", back_populates="crawl_jobs")
    pages = relationship("CrawledPage", back_populates="crawl_job", cascade="all, delete-orphan")
    issues = relationship("SEOIssue", back_populates="crawl_job", cascade="all, delete-orphan")
    links = relationship("PageLink", back_populates="crawl_job", cascade="all, delete-orphan")


class CrawledPage(Base):
    __tablename__ = "crawled_pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    crawl_job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    final_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    content_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    redirect_chain_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Measured performance & payload
    response_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ttfb_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    html_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    script_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stylesheet_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    has_compression: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cache_control: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    security_headers_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Measured on-page content & head
    title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    title_length: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    meta_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    meta_description_length: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    canonical_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    meta_robots: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    x_robots_tag: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    lang: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    has_viewport: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_charset: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_favicon: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Headings & content
    h1_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    h1_text: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    headings_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    text_to_html_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    readability_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Images & links
    images_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    images_missing_alt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    internal_links_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    external_links_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    nofollow_links_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    broken_links_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Social & structured data
    has_og_tags: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_twitter_tags: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_schema_jsonld: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    schema_types_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    hreflang_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    aeo_geo_signals_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    body_text_sample: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    page_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    crawl_job = relationship("CrawlJob", back_populates="pages")


class PageLink(Base):
    __tablename__ = "page_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    crawl_job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("crawl_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_page_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("crawled_pages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    target_url: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    anchor_text: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_nofollow: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    crawl_job = relationship("CrawlJob", back_populates="links")
