from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth & Users ----------
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class AdminUserUpdate(BaseModel):
    role: Optional[str] = Field(default=None, pattern="^(user|admin)$")
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Projects ----------
class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    base_url: str = Field(min_length=3, max_length=500)
    max_pages: int = Field(default=30, ge=1, le=200)
    max_depth: int = Field(default=3, ge=1, le=5)
    crawl_delay_ms: int = Field(default=200, ge=0, le=5000)
    respect_robots: bool = True
    use_playwright: bool = False
    auto_crawl_frequency: str = Field(default="none", pattern="^(none|daily|weekly)$")


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    max_pages: Optional[int] = Field(default=None, ge=1, le=200)
    max_depth: Optional[int] = Field(default=None, ge=1, le=5)
    crawl_delay_ms: Optional[int] = Field(default=None, ge=0, le=5000)
    respect_robots: Optional[bool] = None
    use_playwright: Optional[bool] = None
    auto_crawl_frequency: Optional[str] = Field(default=None, pattern="^(none|daily|weekly)$")
    brand_name: Optional[str] = Field(default=None, max_length=120)
    brand_color: Optional[str] = Field(default=None, max_length=20)
    webhook_url: Optional[str] = Field(default=None, max_length=500)
    min_score_threshold: Optional[float] = Field(default=None, ge=0, le=100)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    owner_id: int
    name: str
    domain: str
    base_url: str
    max_pages: int
    max_depth: int
    crawl_delay_ms: int
    respect_robots: bool
    use_playwright: bool
    auto_crawl_frequency: str = "none"
    brand_name: Optional[str] = None
    brand_color: Optional[str] = None
    webhook_url: Optional[str] = None
    ci_api_token: Optional[str] = None
    min_score_threshold: float = 75.0
    created_at: datetime
    updated_at: datetime


# ---------- Crawls & Pages ----------
class CrawlStartRequest(BaseModel):
    engine: str = Field(default="httpx_bs4", pattern="^(httpx_bs4|scrapy|playwright)$")
    max_pages: Optional[int] = Field(default=None, ge=1, le=200)
    max_depth: Optional[int] = Field(default=None, ge=1, le=5)


class CrawlJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    status: str
    engine: str
    pages_discovered: int
    pages_crawled: int
    error_message: Optional[str] = None
    robots_txt_found: Optional[bool] = None
    sitemap_found: Optional[bool] = None
    sitemap_urls_count: Optional[int] = None
    ssl_valid: Optional[bool] = None
    ssl_issuer: Optional[str] = None
    ssl_expires_at: Optional[str] = None
    tech_stack_json: Optional[List[str]] = None
    llms_txt_found: Optional[bool] = None
    ai_bots_policy_json: Optional[Dict[str, Any]] = None
    crawl_log_json: Optional[List[Dict[str, Any]]] = None
    overall_score: Optional[float] = None
    technical_score: Optional[float] = None
    content_score: Optional[float] = None
    performance_score: Optional[float] = None
    links_score: Optional[float] = None
    indexability_score: Optional[float] = None
    aeo_score: Optional[float] = None
    geo_score: Optional[float] = None
    eeat_score: Optional[float] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class CrawledPageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    crawl_job_id: int
    project_id: int
    url: str
    final_url: str
    path: str
    depth: int
    status_code: int
    content_type: Optional[str] = None
    response_time_ms: Optional[float] = None
    ttfb_ms: Optional[float] = None
    html_bytes: int
    script_count: int
    stylesheet_count: int
    has_compression: bool
    cache_control: Optional[str] = None
    security_headers_json: Optional[Dict[str, Any]] = None
    title: Optional[str] = None
    title_length: int
    meta_description: Optional[str] = None
    meta_description_length: int
    canonical_url: Optional[str] = None
    meta_robots: Optional[str] = None
    x_robots_tag: Optional[str] = None
    lang: Optional[str] = None
    has_viewport: bool
    has_charset: bool
    has_favicon: bool
    h1_count: int
    h1_text: Optional[str] = None
    headings_json: Optional[Dict[str, Any]] = None
    word_count: int
    text_to_html_ratio: float
    readability_score: Optional[float] = None
    images_count: int
    images_missing_alt: int
    internal_links_count: int
    external_links_count: int
    nofollow_links_count: int
    broken_links_count: int
    has_og_tags: bool
    has_twitter_tags: bool
    has_schema_jsonld: bool
    schema_types_json: Optional[List[str]] = None
    hreflang_json: Optional[List[Dict[str, Any]]] = None
    page_score: Optional[float] = None
    created_at: datetime


class SEOIssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    crawl_job_id: int
    project_id: int
    page_id: Optional[int] = None
    rule_id: str
    category: str
    severity: str
    title: str
    description: str
    recommendation: str
    affected_url: Optional[str] = None
    evidence: Optional[str] = None
    created_at: datetime


# ---------- Keywords ----------
class KeywordDiscoverRequest(BaseModel):
    seed_keywords: List[str] = Field(default_factory=list, max_length=10)
    include_autocomplete: bool = True


class KeywordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    crawl_job_id: Optional[int] = None
    keyword: str
    source: str
    frequency: int
    tf_idf_score: Optional[float] = None
    in_title: bool
    in_h1: bool
    in_meta: bool
    in_url: bool
    search_volume: Optional[int] = None
    difficulty: Optional[float] = None
    cpc: Optional[float] = None
    created_at: datetime


# ---------- Competitors ----------
class CompetitorCreate(BaseModel):
    competitor_url: str = Field(min_length=3, max_length=500)
    max_pages: int = Field(default=10, ge=1, le=30)


class CompetitorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    competitor_domain: str
    competitor_url: str
    status: str
    overall_score: Optional[float] = None
    technical_score: Optional[float] = None
    content_score: Optional[float] = None
    performance_score: Optional[float] = None
    links_score: Optional[float] = None
    indexability_score: Optional[float] = None
    pages_analyzed: int
    avg_word_count: Optional[float] = None
    avg_response_ms: Optional[float] = None
    summary_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime


# ---------- Backlinks ----------
class BacklinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    source_url: str
    source_domain: str
    target_url: str
    anchor_text: Optional[str] = None
    rel_type: str
    source_type: str
    is_nofollow: bool
    created_at: datetime


# ---------- GSC ----------
class GSCMetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    date: Optional[str] = None
    query: Optional[str] = None
    page: Optional[str] = None
    clicks: int
    impressions: int
    ctr: float
    position: float
    source: str
    created_at: datetime


# ---------- AI ----------
class AIAnalyzeRequest(BaseModel):
    model: Optional[str] = None
    focus: str = Field(default="full_audit", pattern="^(full_audit|meta_rewrites|content_gaps|technical_fixes)$")


class AIChatRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=4000)
    model: Optional[str] = None


# ---------- Admin Settings ----------
class SettingUpdateItem(BaseModel):
    key: str
    value: str
    is_secret: bool = False


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: Optional[int] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details: Optional[str] = None
    created_at: datetime
