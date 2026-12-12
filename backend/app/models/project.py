from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    max_pages: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    max_depth: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    crawl_delay_ms: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    respect_robots: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    use_playwright: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_crawl_frequency: Mapped[str] = mapped_column(
        String(20), default="none", server_default="none", nullable=False
    )
    brand_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    brand_color: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    webhook_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    ci_api_token: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    min_score_threshold: Mapped[float] = mapped_column(
        Float, default=75.0, server_default="75.0", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    owner = relationship("User", back_populates="projects")
    crawl_jobs = relationship("CrawlJob", back_populates="project", cascade="all, delete-orphan")
    keywords = relationship("Keyword", back_populates="project", cascade="all, delete-orphan")
    competitors = relationship("CompetitorAnalysis", back_populates="project", cascade="all, delete-orphan")
    backlinks = relationship("BacklinkRecord", back_populates="project", cascade="all, delete-orphan")
    gsc_metrics = relationship("GSCMetric", back_populates="project", cascade="all, delete-orphan")
