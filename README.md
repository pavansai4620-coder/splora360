# Splora360 — Search Beyond Limits.

An open-source, self-hosted SEO & Digital Intelligence SaaS platform inspired by SEMrush and Ahrefs—built with **zero paid APIs** and strict data provenance transparency.

## Features

- **Authentication & RBAC**: Argon2id password hashing + JWT bearer auth, first-user admin bootstrap, user management & audit logs.
- **Website Projects & Persistent Crawler**: Supports **HTTPX + BeautifulSoup**, **Scrapy** spider, and **Playwright** headless Chromium engines with `robots.txt` compliance, sitemap seeding, timeouts, and SSRF protection.
- **47-Rule Technical & On-Page SEO Audit**: Evaluates Technical/Security, Content, Performance, Links/Schema, and Indexability rules deterministically.
- **Splora Orbit & 5-Pillar Scoring**: Weighted 0–100 scoring across all 5 pillars rendered via an interactive D3 orbital visualization.
- **Keyword Discovery**: Real TF-IDF extraction from crawled pages + free public autocomplete suggestions (honestly labels Search Volume, Difficulty, and CPC as `N/A`).
- **Competitor Comparison**: Live-crawls competitor sites with the same 47-rule engine for fair side-by-side radar benchmarking.
- **Link Profile & Partial Backlinks**: D3 internal link equity (PageRank-style) graph + CSV backlinks import.
- **Google Search Console Integration**: Authentic GSC Performance CSV import + optional free Google OAuth2 API sync.
- **Optional Local AI Assistant**: Connects to your local **Ollama** instance grounded strictly in your site's measured crawl findings.
- **Reports**: Branded ReportLab **PDF**, multi-sheet OpenPyXL **Excel (.xlsx)**, and UTF-8 **CSV** exports.

---

## Local Development Setup

### 1. Backend (FastAPI + SQLite)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
# Optional for JS rendering: playwright install chromium
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite + TypeScript)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Docker Deployment
```bash
cp .env.example .env
docker compose up --build
```
Frontend will be available at `http://localhost:3000` and API at `http://localhost:8000`.

### 4. Running Tests
```bash
cd backend
pytest -v
```
