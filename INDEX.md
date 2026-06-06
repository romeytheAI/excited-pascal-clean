# 📇 PROJECT INDEX — Ohio DPS CRM Dashboard

> **Rule**: Every file added to this project MUST be registered here.  
> **Last Updated**: 2026-06-05  
> **Status Legend**: ✅ Tested | 🟡 Untested | 🔴 Broken | 🚧 Stub/WIP

---

## Quick Lookup

| Start the app | `dashboard/app.py` |
| Change DB schema | `db/models.py` |
| Change DB session / connection | `db/session.py` |
| Change user authentication / hashing | `db/auth.py` |
| Change triage logic | `processing/triage.py` |
| Change routing / outbound logic | `processing/router.py` |
| Change PDF parser | `ingestion/pdf_parser.py` |
| Change search scraper / crawler | `ingestion/scraper.py` |
| Run tests | `tests/` |

---

## File Registry

### Root Files

| File | Purpose | Depends On | Test Status |
|------|---------|------------|-------------|
| `requirements.txt` | Python dependencies | — | — |
| `.env.example` | Template for local env vars | — | — |
| `INDEX.md` | This file — master project index | — | — |
| `AGENT.md` | **READ FIRST** — Mandatory agent operating procedures: file placement, test coverage, INDEX maintenance | `INDEX.md` | — |
| `API_CONTRACT.md` | Every API endpoint's exact request/response schema | — | — |
| `ERROR_CATALOG.md` | Centralized error code definitions | — | — |
| `PATTERNS.md` | Reusable code patterns and styling tokens | — | — |
| `CHANGELOG.md` | Running log of what changed, when, and why | — | — |
| `BUILD_ORDER.md` | Build order phases | — | — |
| `Dockerfile` | Image configuration for Docker deployments | — | — |
| `docker-compose.yml` | Port maps and db volume mounts | `Dockerfile` | — |
| `setup.bat` | Offline runtime initialization script | — | — |
| `launcher_x64.exe` | Native wrapper for x64 systems | `python_embed/`, `playwright_browsers/` | — |
| `launcher_arm64.exe` | Native wrapper for ARM64 systems | `python_embed/`, `playwright_browsers/` | — |
| `launcher_x86.exe` | Native wrapper for x86 systems | `python_embed/`, `playwright_browsers/` | — |

---

### `dashboard/` — Streamlit GUI App

| File | Purpose | Depends On | Test Status |
|------|---------|------------|-------------|
| `dashboard/app.py` | Main Streamlit multipage application layout (Attorney leads panel, OSINT discovery dockets, administration seeder, user management, and DB backups) | `db/`, `ingestion/`, `processing/` | ✅ |

---

### `db/` — Database Schema & Security Authentication

| File | Purpose | Depends On | Test Status |
|------|---------|------------|-------------|
| `db/__init__.py` | Package initializer | — | — |
| `db/session.py` | Session Local builder and SQLite initialization engine | `SQLAlchemy` | ✅ |
| `db/models.py` | Database tables (leads, settings, dead_letter_queue, users) | `db/session.py` | ✅ |
| `db/auth.py` | PBKDF2 password hashing, comparison secure helpers, and default admin seeder | `db/models.py` | ✅ |
| `db/legal_knowledge.py` | Local database of Ohio-specific laws, precedents, and county verdict stats | — | ✅ |

---

### `ingestion/` — Scrapers, Crawlers & Document Parsers

| File | Purpose | Depends On | Test Status |
|------|---------|------------|-------------|
| `ingestion/__init__.py` | Package initializer | — | — |
| `ingestion/scraper.py` | Playwright stealth crawler navigating Ohio DPS retrieval portal and bypassing Captchas | `playwright`, `playwright-stealth`, `twocaptcha` | ✅ |
| `ingestion/download_queue.py` | Spools and downloads PDFs from scraped document lists | `db/` | ✅ |
| `ingestion/pdf_parser.py` | Reads and extracts motorist information, severity metrics, and insurance policies from OH-1 reports | `pdfplumber` | ✅ |

---

### `processing/` — Pipelines, Core Engines & Outbound Routing

| File | Purpose | Depends On | Test Status |
|------|---------|------------|-------------|
| `processing/__init__.py` | Package initializer | — | — |
| `processing/triage.py` | Case triage value scoring and validation checks | `db/` | ✅ |
| `processing/router.py` | CallRail V3 outbound SMS routing client and Dead Letter Queue router | `db/` | ✅ |
| `processing/cron_jobs.py` | Automatic background cron jobs for retrying DLQ failures | `db/`, `processing/router.py` | ✅ |
| `processing/legal_workflow.py` | Multi-state parallel coordinator for state-specific legal code analysis | `db/` | ✅ |

---

### `tests/` — Test Suite

| File | Tests For | Coverage | Test Status |
|------|-----------|----------|-------------|
| `tests/__init__.py` | Package initializer | — | — |
| `tests/test_crm.py` | Core scoring triage algorithms, ingestion flow pipelines, and settings checklists | 97% | ✅ |
| `tests/test_app.py` | Streamlit login forms, pipeline stages, stats widgets, and daemon run checks | 100% | ✅ |
| `tests/test_auth.py` | Password hash values, secure comparisons, and default administrative database seeding | 100% | ✅ |
| `tests/test_models.py` | SQLAlchemy database table declarations and CRUD queries | 100% | ✅ |
| `tests/test_scraper.py` | Playwright browser setups, proxy url overrides, solve captcha mockers, and fallbacks | 100% | ✅ |
| `tests/test_playwright_dashboard.py` | Playwright E2E browser tests for login, user accounts, and role permissions | 100% | ✅ |
