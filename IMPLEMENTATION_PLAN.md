# Splora360 — Complete Architecture & Implementation Plan

> **Tagline:** Search Beyond Limits.  
> **Stack:** FastAPI · SQLAlchemy · Alembic · SQLite/PostgreSQL · Argon2 · JWT · Scrapy/BeautifulSoup/Playwright · Ollama · ReportLab/OpenPyXL · React · Vite · TypeScript · Tailwind CSS · Radix/Shadcn · Framer Motion · D3.js · Recharts · Docker

---

## 1. System Architecture

Splora360 follows a clean modular monolith architecture on the backend with an asynchronous background crawl/analysis job runner, paired with a React + TypeScript SPA frontend.

```
┌──────────────────────────────────────────────────────────────────────┐
│                         Splora360 Frontend                           │
│  React 18 · Vite · TypeScript · Tailwind · Radix UI · Framer Motion  │
│  D3.js (Splora Orbit & Link Graph) · Recharts · TanStack Query/Table │
└─────────────────────────────────┬────────────────────────────────────┘
                                  │ REST JSON + Blob Downloads (/api/v1)
┌─────────────────────────────────▼────────────────────────────────────┐
│                       FastAPI Backend (/api/v1)                      │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ │
│  │ Auth & Admin │ │ Projects &   │ │ Crawl Jobs & │ │ Scoring &    │ │
│  │ (JWT/Argon2) │ │ Overview     │ │ SSRF Guard   │ │ 45+ Rules    │ │
│  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘ │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ │
│  │ Keywords &   │ │ Backlinks &  │ │ Ollama Local │ │ PDF / XLSX / │ │
│  │ Competitors  │ │ GSC Import   │ │ AI Assistant │ │ CSV Reports  │ │
│  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘ │
└────────┬────────────────────────┬───────────────────────────┬────────┘
         │                        │                           │
┌────────▼────────┐      ┌────────▼────────┐         ┌────────▼────────┐
│ SQLite /        │      │ Crawler Engine  │         │ Ollama (Local)  │
│ PostgreSQL      │      │ httpx + BS4 +   │         │ Optional LLM    │
│ (SQLAlchemy 2)  │      │ Scrapy/Playwright│        │ /api/tags, chat │
└─────────────────┘      └─────────────────┘         └─────────────────┘
```

### Data Honesty & Provenance Policy
Every metric returned by the API and rendered in the UI carries or distinguishes provenance:
- **Measured**: Directly observed from HTTP responses, DNS/TLS inspection, HTML DOM parsing, robots.txt/sitemap.xml, or Playwright navigation timing.
- **Estimated**: Derived deterministically from measured data (e.g., TF-IDF keyword prominence, internal PageRank equity, weighted SEO scores, autocomplete suggestion rank).
- **Unavailable (`N/A`)**: Metrics that require paid third-party crawl indexes (e.g., global external backlink counts, monthly search volume, CPC) are explicitly displayed as `N/A` unless imported by the user (e.g., GSC CSV/API or Backlink CSV import).

---

## 2. Folder Structure

```
Splora360/
├── IMPLEMENTATION_PLAN.md
├── README.md
├── .env.example
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   └── app/
│       ├── __init__.py
│       ├── main.py
│       ├── core/
│       │   ├── config.py          # Pydantic settings from env
│       │   ├── database.py        # SQLAlchemy engine & session (SQLite/PostgreSQL)
│       │   ├── security.py        # Argon2id hashing, JWT create/verify, dependencies
│       │   └── ssrf.py            # SSRF URL/IP validation & private-range blocker
│       ├── models/
│       │   ├── __init__.py
│       │   ├── user.py
│       │   ├── project.py
│       │   ├── crawl.py
│       │   ├── seo_audit.py
│       │   ├── keyword.py
│       │   ├── competitor.py
│       │   ├── backlink.py
│       │   ├── gsc.py
│       │   └── system_setting.py
│       ├── schemas/
│       │   └── ...                # Pydantic v2 request/response DTOs
│       ├── services/
│       │   ├── crawler/
│       │   │   ├── fetcher.py     # httpx + BS4 + optional Playwright & Scrapy adapter
│       │   │   ├── robots.py      # robots.txt & sitemap.xml parser
│       │   │   ├── parser.py      # DOM, metadata, headings, links, schema, tech stack
│       │   │   └── runner.py      # Persistent background job queue & worker
│       │   ├── seo/
│       │   │   ├── rules.py       # 45+ deterministic technical & on-page SEO rules
│       │   │   └── scoring.py     # Weighted 5-pillar SEO scoring engine
│       │   ├── keywords.py        # TF-IDF extraction + free autocomplete discovery
│       │   ├── competitors.py     # Side-by-side domain crawl comparison
│       │   ├── backlinks.py       # Internal link equity graph + CSV/CommonCrawl import
│       │   ├── gsc.py             # GSC CSV import + optional Google OAuth2 API sync
│       │   ├── ai_assistant.py    # Optional Ollama local LLM client grounded in project data
│       │   └── reports.py         # ReportLab PDF, OpenPyXL XLSX, CSV generators
│       ├── api/
│       │   ├── deps.py
│       │   └── routes/
│       │       ├── auth.py
│       │       ├── projects.py
│       │       ├── crawls.py
│       │       ├── audit.py
│       │       ├── keywords.py
│       │       ├── competitors.py
│       │       ├── backlinks.py
│       │       ├── gsc.py
│       │       ├── ai.py
│       │       ├── reports.py
│       │       └── admin.py
│       └── tests/
│           ├── conftest.py
│           ├── test_auth.py
│           ├── test_ssrf.py
│           ├── test_projects_and_ownership.py
│           ├── test_seo_rules_and_scoring.py
│           ├── test_crawler_and_reports.py
│           └── test_keywords_backlinks_gsc.py
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── index.css              # Design tokens (light/dark), typography, animations
        ├── lib/
        │   ├── api.ts             # Typed API client with JWT refresh & error handling
        │   ├── utils.ts
        │   └── theme.ts
        ├── stores/
        │   ├── authStore.ts       # Zustand auth & user session store
        │   └── uiStore.ts         # Theme, sidebar, active project state
        ├── components/
        │   ├── brand/
        │   │   └── SploraLogo.tsx # Custom orbital SVG logo
        │   ├── ui/                # Customized Shadcn/Radix primitives
        │   ├── charts/
        │   │   ├── SploraOrbit.tsx    # Signature D3/SVG interactive 5-pillar orbit
        │   │   ├── ScoreTrendChart.tsx
        │   │   └── LinkGraphChart.tsx # D3 force/radial internal link visualization
        │   └── layout/
        │       ├── AppShell.tsx
        │       ├── Sidebar.tsx
        │       └── TopBar.tsx
        └── pages/
            ├── AuthPage.tsx
            ├── DashboardPage.tsx
            ├── ProjectsPage.tsx
            ├── DomainOverviewPage.tsx
            ├── SiteAuditPage.tsx
            ├── OnPageInspectorPage.tsx
            ├── PerformancePage.tsx
            ├── KeywordsPage.tsx
            ├── CompetitorsPage.tsx
            ├── BacklinksPage.tsx
            ├── SearchConsolePage.tsx
            ├── AiAssistantPage.tsx
            ├── ReportsPage.tsx
            └── AdminSettingsPage.tsx
```

---

## 3. Database Schema (SQLite & PostgreSQL Compatible)

- `users`: `id`, `email` (unique), `full_name`, `hashed_password` (Argon2id), `role` (`user`|`admin`), `is_active`, `created_at`, `updated_at`
- `projects`: `id`, `owner_id` (FK `users.id`), `name`, `domain`, `base_url`, `max_pages`, `max_depth`, `crawl_delay_ms`, `respect_robots`, `use_playwright`, `created_at`, `updated_at`
- `crawl_jobs`: `id`, `project_id` (FK `projects.id`), `status` (`queued`|`running`|`completed`|`failed`|`cancelled`), `engine` (`httpx_bs4`|`scrapy`|`playwright`), `pages_discovered`, `pages_crawled`, `error_message`, `robots_txt_found`, `sitemap_found`, `ssl_valid`, `ssl_issuer`, `ssl_expires_at`, `overall_score`, `technical_score`, `content_score`, `performance_score`, `links_score`, `indexability_score`, `started_at`, `completed_at`, `created_at`
- `crawled_pages`: `id`, `crawl_job_id` (FK `crawl_jobs.id`), `project_id`, `url`, `final_url`, `path`, `depth`, `status_code`, `content_type`, `response_time_ms`, `ttfb_ms`, `html_bytes`, `word_count`, `title`, `title_length`, `meta_description`, `meta_description_length`, `canonical_url`, `meta_robots`, `x_robots_tag`, `h1_count`, `h1_text`, `headings_json`, `images_count`, `images_missing_alt`, `internal_links_count`, `external_links_count`, `broken_links_count`, `has_viewport`, `has_favicon`, `has_og_tags`, `has_twitter_tags`, `has_schema_jsonld`, `schema_types_json`, `hreflang_json`, `script_count`, `stylesheet_count`, `has_compression`, `cache_control`, `security_headers_json`, `text_to_html_ratio`, `readability_score`, `page_score`, `created_at`
- `page_links`: `id`, `crawl_job_id`, `source_page_id`, `source_url`, `target_url`, `anchor_text`, `is_internal`, `is_nofollow`, `status_code`
- `seo_issues`: `id`, `crawl_job_id`, `project_id`, `page_id` (nullable for site-wide rules), `rule_id`, `category`, `severity` (`critical`|`warning`|`info`), `title`, `description`, `recommendation`, `affected_url`, `evidence`
- `keywords`: `id`, `project_id`, `crawl_job_id`, `keyword`, `source` (`measured_onpage`|`estimated_autocomplete`), `frequency`, `tf_idf_score`, `in_title`, `in_h1`, `in_meta`, `in_url`, `search_volume` (nullable -> N/A), `difficulty` (nullable -> N/A), `cpc` (nullable -> N/A), `created_at`
- `competitor_analyses`: `id`, `project_id`, `competitor_domain`, `competitor_url`, `status`, `overall_score`, `technical_score`, `content_score`, `performance_score`, `links_score`, `indexability_score`, `pages_analyzed`, `avg_word_count`, `avg_response_ms`, `summary_json`, `created_at`
- `backlink_records`: `id`, `project_id`, `source_url`, `source_domain`, `target_url`, `anchor_text`, `rel_type`, `source_type` (`internal_crawl`|`user_import`|`commoncrawl`), `is_nofollow`, `first_seen`
- `gsc_metrics`: `id`, `project_id`, `date`, `query`, `page`, `clicks`, `impressions`, `ctr`, `position`, `source` (`csv_import`|`gsc_api`), `created_at`
- `system_settings`: `key` (PK), `value`, `is_secret`, `updated_at`
- `audit_logs`: `id`, `user_id`, `action`, `resource_type`, `resource_id`, `details`, `created_at`

---

## 4. API Contracts (`/api/v1`)

| Module | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `PUT /auth/me` |
| Projects | `GET /projects`, `POST /projects`, `GET /projects/{id}`, `PUT /projects/{id}`, `DELETE /projects/{id}`, `GET /projects/{id}/overview` |
| Crawls | `POST /projects/{id}/crawls`, `GET /projects/{id}/crawls`, `GET /crawls/{job_id}`, `POST /crawls/{job_id}/cancel`, `GET /crawls/{job_id}/pages`, `GET /crawls/{job_id}/pages/{page_id}` |
| Audit & Scoring | `GET /crawls/{job_id}/issues`, `GET /crawls/{job_id}/rules`, `GET /crawls/{job_id}/score-breakdown` |
| Keywords | `GET /projects/{id}/keywords`, `POST /projects/{id}/keywords/discover`, `DELETE /projects/{id}/keywords/{kw_id}` |
| Competitors | `GET /projects/{id}/competitors`, `POST /projects/{id}/competitors`, `DELETE /projects/{id}/competitors/{comp_id}` |
| Backlinks | `GET /projects/{id}/backlinks`, `GET /projects/{id}/backlinks/internal-graph`, `POST /projects/{id}/backlinks/import` |
| GSC | `GET /projects/{id}/gsc/summary`, `POST /projects/{id}/gsc/import-csv`, `GET /projects/{id}/gsc/auth-url`, `POST /projects/{id}/gsc/sync` |
| AI Assistant | `GET /ai/status`, `POST /projects/{id}/ai/analyze`, `POST /projects/{id}/ai/chat` |
| Reports | `GET /projects/{id}/reports/pdf`, `GET /projects/{id}/reports/xlsx`, `GET /projects/{id}/reports/csv` |
| Admin | `GET /admin/users`, `PATCH /admin/users/{id}`, `GET /admin/settings`, `PUT /admin/settings`, `GET /admin/stats`, `GET /admin/audit-logs` |

---

## 5. Implementation Checklist

- [x] Phase 0: Architecture, folder structure, schema, API contracts (`IMPLEMENTATION_PLAN.md`)
- [x] Phase 1: Backend setup, SQLAlchemy models, Alembic migrations, Argon2 + JWT auth, SSRF guard
- [x] Phase 2: Project CRUD, domain overview, dashboard APIs
- [x] Phase 3: Persistent background crawler (httpx/BS4 + Scrapy/Playwright), robots.txt, sitemap, DOM parser
- [x] Phase 4: 45+ deterministic SEO audit rules & 5-pillar scoring engine
- [x] Phase 5: Keyword discovery (TF-IDF + free autocomplete) & competitor comparison
- [x] Phase 6: Partial backlink analysis (internal link graph + CSV import) & GSC integration (CSV + optional OAuth2)
- [x] Phase 7: Optional local Ollama AI assistant & PDF/XLSX/CSV reports
- [x] Phase 8: Splora360 Premium Frontend (Orbit, Bento Dashboard, all 14+ views, light/dark themes)
- [x] Phase 9: Comprehensive backend/frontend tests, Dockerfiles, docker-compose, README, full verification
