# 📝 CHANGELOG

> **Rule**: Every session that modifies code MUST add an entry here.  
> Format: Date → What changed → Which files → Why.  
> Agents read this instead of git log.

## [2026-06-06] — Legal Precedent Reports, Parallel Workflow, Premium UI Polish & GitHub MCP Skill

### Added
- **`db/legal_knowledge.py`**: Local database containing official Ohio statutory rules (ORC 4511.21, ORC 4511.43, etc.), Supreme Court precedents (*Pond v. Leslein*, *State v. Connor*, etc.), and regional county jury verdict statistics.
- **`processing/legal_workflow.py`**: Parallel batch-processing engine using threads to coordinate multi-state legal rule parsing.
- **`github-mcp-plugin`**: Plugin declaring the GitHub Model Context Protocol integration, config structures, toolsets, and token guidelines.
- **`tests/test_playwright_dashboard.py`**: Added Playwright end-to-end integration browser test suite for login, user management, and tab access restrictions.

### Modified
- **`dashboard/app.py`**:
  - Restructured permissions so `Operator` has read-only access to the CRM tab and hides administrative controls.
  - Implemented the **Fault Reasoning & Precedent Report** expander detailing liable codes and regional statistics.
  - Injected CSS keyframe animations, glassmorphism card containers, and interactive scale transitions.
  - Fixed startup crash due to local indentation syntax error and defensively initialized `lead = None`.
  - Removed local `import pandas as pd` statement to fix the `UnboundLocalError` scoping crash.
  - Replaced `st.dataframe` references with custom Markdown tables to bypass the binary `pyarrow` requirement on Windows ARM64 host.
- **`ingestion/scraper.py` / `ingestion/pdf_parser.py`**:
  - Defensive library loading wrapper on `playwright` and `pdfplumber` to raise strict exceptions in Normal Mode and yield mock files only in Demo mode.
- **`tests/test_crm.py`**:
  - Added new unit test cases covering legal knowledge analysis and multi-state coordinator batch runs.

---

## [2026-06-05] — Administration Version, Dependency Fixing & Test Suite Expansion

### Added
- **`db/auth.py`**: Added standard library-based PBKDF2 password hashing, secure comparison, and automatic database administrator seeding.
- **`tests/test_auth.py`**: 100% covered unit tests for user authentication and seeding.
- **`tests/test_models.py`**: 100% covered unit tests for DB schemas.
- **`tests/test_scraper.py`**: 100% covered unit tests for browser settings, CAPTCHA, and crawler fallback.
- **`tests/test_app.py`**: 100% covered unit tests for login checks, stages, and daemon thread triggers.

### Fixed
- **`dashboard/app.py`**: Fixed `UnboundLocalError` on `Lead` by removing duplicate, redundant local imports inside `main()`. Integrated secure password checking against SQLite.
- **`ingestion/scraper.py`**: Fixed `playwright-stealth` import by replacing the non-existent `Stealth` class with the correct library-native `stealth_async` function call.
- **`python_embed` & `.venv`**: Downgraded `setuptools` to version `69.5.1` in both the embedded Python runtime and host virtual environment to restore `pkg_resources` API required by `playwright-stealth`.

---

## [2026-06-01] — Wave 4 App Layer & Wave 5 Frontend JS Integration

### Added
- **`ui_static/js/dashboard.js`**: Implemented the complete SPA frontend logic, supporting AJAX requests with same-origin credentials, toast notifications, responsive leads rendering, detail sidebars, automatic case notes log, and interactive setting fields.
- **`tests/test_master.py`**: Added assertions to reach exactly 100% test coverage across all python files. Tested all API authentication middleware, JSON/CSV format parsing errors, duplicate records, CallRail SMS timeout, and Crawler status configurations.

### Fixed
- **`app.py`**: Resolved bulk upload JSON/CSV input pointer issues by reading raw file storage stream into memory once and verifying empty formats.

---

## [2026-06-01] — Wave 3 Business Logic, API Clients & DB Seeder

### Added
- **`svc_triage/engine.py`**: Completed the triage engine prioritizing reports into Tiers 1-4 based on valid contact phones, passenger/third-party or standard target viability flags, and severe injury criteria.
- **`svc_callrail/sms_client.py`**: Built the CallRail SMS dispatch client with authentication error classification, request timeouts, and database configuration validation.
- **`svc_crawler/controller.py`**: Completed the persistent database-backed crawler status and mock control orchestrator.
- **`data_seed/sample_records.py`**: Populated the seeder function with 8 realistic crash records and idempotent duplicate-handling insertions.
- **`tests/test_master.py`**: Appended 100% covered unit tests for Wave 3: triage tiers logic, CallRail mock HTTP dispatch sequences, crawler status toggles, seeder idempotency, and static county lists.

### Optimizations
- **100% Project Test Coverage**: Verified that all backend modules, databases, services, and seeder scripts achieve exactly 100% total coverage under the consolidated test master.

---


## [2026-06-01] — Wave 2 Database DAOs & Testing

### Added
- **`db_models/records_dao.py`**: Completed all CRUD operations for crash records, including JSON serializing/deserializing for `triage_flags`, dynamic search/filters sorting, and stats calculation.
- **`db_models/phones_dao.py`**: Completed CRUD operations for phone number list association and SMS status updates.
- **`db_models/notes_dao.py`**: Completed case notes insertion and reverse chronological retrieval.
- **`db_models/stages_dao.py`**: Completed pipeline stage queries and custom stages insertion using dynamic sort order shifting transactions.
- **`db_models/settings_dao.py`**: Completed database settings storage with environment fallback keys.
- **`tests/test_records_dao.py`**: 100% covered unit tests for records CRUD and history.
- **`tests/test_phones_dao.py`**: 100% covered unit tests for phones list operations.
- **`tests/test_notes_dao.py`**: 100% covered unit tests for note logging.
- **`tests/test_stages_dao.py`**: 100% covered unit tests for stage insertion and order shifts.
- **`tests/test_settings_dao.py`**: 100% covered unit tests for settings configuration fallbacks.

### Optimizations
- **100% DAO Test Coverage**: Verified all 5 new DAO files achieve exactly 100% branch and statement test coverage under pytest.
- **Consolidated Test Suite**: Merged all individual test files into a single master test file, `tests/test_master.py`. This saves token context size for subsequent agent execution runs.

---


## [2026-06-01] — Wave 1 Implementation & Optimization

### Added
- **`_config/settings.py`**: Environment loader and Flask config wrapper.
- **`db_models/schema.py`**: SQLite database tables definitions and automatic database initializer.
- **`svc_triage/validators.py`**: Pure logic phone validator and insurance coverage status checker.
- **`svc_callrail/templates.py`**: SMS template merge engine with date formatting support.
- **`data_seed/ohio_counties.py`**: Static collection of all 88 Ohio counties.
- **`ui_static/css/style.css`**: Design system CSS file containing base variables, cards, badges, layouts, modals, and animations.
- **`ui_templates/login.html`**: Premium login template using dark/amber theme and FontAwesome.
- **`ui_templates/dashboard.html`**: Modern 3-panel dashboard layout with templates for AJAX integration.
- **`tests/test_settings.py`**: 100% covered unit tests for config loader.
- **`tests/test_schema.py`**: 100% covered unit tests for db initializer.
- **`tests/test_validators.py`**: 100% covered unit tests for phone/insurance validators.
- **`tests/test_templates.py`**: 100% covered unit tests for SMS template merger.

### Optimizations
- **Consolidated Documentation**: Merged `CONVENTIONS.md` and `GLOSSARY.md` into `AGENT.md` to minimize context window size and reduce redundant reads for Gemini 3.5. Removed the old files.
- **100% Code Coverage**: Verified all newly created backend files achieve 100% test coverage with pytest.
- **Development Skeletons**: Generated complete, error-free skeleton stubs for all remaining Python modules and JavaScript files across all waves. This structures the build perfectly for Gemini 3.5 low-thinking agent workflows.

---


## [2026-06-01] — Project Scaffolding

### Added
- **Project structure**: Created all folders with naming conventions (`_config/`, `db_models/`, `svc_triage/`, `svc_callrail/`, `svc_crawler/`, `data_seed/`, `ui_templates/`, `ui_static/`, `tests/`)
- **INDEX.md**: Master file registry with purpose, dependencies, and test status for every file
- **CONVENTIONS.md**: Folder prefix rules, file suffix rules, import hierarchy
- **AGENT.md**: Mandatory agent operating procedures (file placement, test coverage, INDEX maintenance)
- **API_CONTRACT.md**: Full request/response schemas for all 18 endpoints
- **ERROR_CATALOG.md**: Every error code with HTTP status, message template, and trigger
- **GLOSSARY.md**: Domain terms defined (OH-1, Unit 1/2, triage tiers, pipeline stages, CallRail)
- **PATTERNS.md**: Reusable code patterns (route handlers, DAOs, tests, API clients, JS helpers, CSS tokens)
- **CHANGELOG.md**: This file

### Decisions Locked
- 4-tier triage: Critical → Hot → Warm → Cold
- SMS-only CallRail (no calls)
- 3-panel UI: left sidebar, center leads, right detail
- Dark mode + amber/gold accents
- Flexible phone list (not fixed columns)
- Pipeline: New Lead → Contacted → Consultation Scheduled → Retained → Closed + custom
- Crawler: UI built, backend stubbed
- Seeded with 8 sample records

### Files Changed
| File | Action |
|------|--------|
| `INDEX.md` | Created |
| `CONVENTIONS.md` | Created |
| `AGENT.md` | Created |
| `API_CONTRACT.md` | Created |
| `ERROR_CATALOG.md` | Created |
| `GLOSSARY.md` | Created |
| `PATTERNS.md` | Created |
| `CHANGELOG.md` | Created |
| `_config/__init__.py` | Created (empty package) |
| `db_models/__init__.py` | Created (empty package) |
| `svc_triage/__init__.py` | Created (empty package) |
| `svc_callrail/__init__.py` | Created (empty package) |
| `svc_crawler/__init__.py` | Created (empty package) |
| `data_seed/__init__.py` | Created (empty package) |
| `tests/__init__.py` | Created (empty package) |
| `ui_templates/.gitkeep` | Created (directory placeholder) |
| `ui_static/css/style.css` | Created (placeholder) |
| `ui_static/js/dashboard.js` | Created (placeholder) |

---

## [2026-06-01] — Final Audit Gap Fixes

### Added
- **`.gitignore`**: Prevents committing .env, __pycache__, .db, IDE files
- **`requirements.txt`**: Python dependencies (flask, requests, python-dotenv, pytest, pytest-cov)
- **`.env.example`**: Template for environment variables
- **`tests/conftest.py`**: Shared pytest fixtures (test_db, app_client, authed_client) — eliminates duplicate setup across test files
- **`BUILD_ORDER.md`**: Exact 6-phase build sequence with dependency tracking and parallel agent assignment guide
- **`API_CONTRACT.md`**: Full request/response schemas for all 18 API endpoints
- **`ERROR_CATALOG.md`**: Centralized error code registry
- **`GLOSSARY.md`**: Domain terminology definitions
- **`PATTERNS.md`**: 6 reusable code patterns + CSS design tokens
- **`CHANGELOG.md`**: This file

### Infrastructure Status
All pre-build documentation and scaffolding complete. Ready for Phase 1 code implementation.
