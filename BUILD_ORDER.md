# 🔨 BUILD ORDER — Parallel Subagent Waves

> **Rule**: Build files in wave order. All agents within a wave run simultaneously.  
> A wave cannot start until ALL agents in the previous wave have completed.  
> Each agent must follow `AGENT.md` procedures (tests, INDEX update, etc.)

---

## Wave Diagram

```
Wave 1 ──────────────────────────────────────────────────────────
  Agent A (Config+Schema)  ║  Agent B (Pure Logic)  ║  Agent C (Frontend CSS+HTML)
  ─────────────────────────╨────────────────────────╨───────────────────────────
                           │
Wave 2 ────────────────────┼─────────────────────────────────────
  Agent D (All DAOs)       ║  Agent C (Frontend JS) ← continues
  ─────────────────────────╨─────────────────────────────────────
                           │
Wave 3 ────────────────────┼─────────────────────────────────────
  Agent E (Services)       ║  Agent F (Seed Data)
  ─────────────────────────╨─────────────────────────────────────
                           │
Wave 4 ────────────────────┼─────────────────────────────────────
  Agent G (App + Routes)
  ───────────────────────────────────────────────────────────────
                           │
Wave 5 ────────────────────┼─────────────────────────────────────
  Agent H (Integration + Full Test Suite)
  ───────────────────────────────────────────────────────────────
```

---

## Wave 1 — Foundation (Zero Dependencies, Full Parallel)

> **3 agents run simultaneously. None depend on each other.**

### Agent A: Config + Schema

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 1 | `_config/settings.py` | Env var loading, `get_setting()`, Flask config | `tests/test_settings.py` |
| 2 | `db_models/schema.py` | All table DDL, `init_db()`, `get_db_path()` | `tests/test_schema.py` |

**Reads**: `PATTERNS.md` (Pattern 2 for DB access), `.env.example` (for var names)  
**Exit criteria**: `init_db()` creates all 5 tables. Tests pass. INDEX updated.

---

### Agent B: Pure Logic

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 3 | `svc_triage/validators.py` | `validate_phone()`, `check_insurance()` | `tests/test_validators.py` |
| 4 | `svc_callrail/templates.py` | Default SMS template, `merge_fields()` | `tests/test_templates.py` |
| 5 | `data_seed/ohio_counties.py` | Static list of 88 Ohio counties | — (static data, no test needed) |

**Reads**: `GLOSSARY.md` (injury codes, unit definitions), `PATTERNS.md` (design patterns)  
**Exit criteria**: All pure functions tested with happy path + edge cases. INDEX updated.

---

### Agent C: Frontend (CSS + HTML Structure)

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 6 | `ui_static/css/style.css` | Full design system: tokens, layout, components, animations | — |
| 7 | `ui_templates/login.html` | Auth page with dark/amber theme | — |
| 8 | `ui_templates/dashboard.html` | 3-panel layout: left nav, center list, right detail sidebar | — |

**Reads**: `PATTERNS.md` (CSS design tokens), `API_CONTRACT.md` (data shapes for HTML structure), `GLOSSARY.md` (UI term definitions)  
**Exit criteria**: HTML references correct CSS classes. Dashboard has all panels, placeholders for dynamic content. INDEX updated.

> **Note**: Agent C does NOT build `dashboard.js` yet — that starts in Wave 2 after the API contract is validated by backend agents.

---

## Wave 2 — Data Access (Depends on Wave 1 Schema)

> **2 agents run simultaneously. Agent D needs schema.py from Wave 1. Agent C continues independently.**

### Agent D: All DAOs

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 9 | `db_models/records_dao.py` | CRUD for `crash_records` table | `tests/test_records_dao.py` |
| 10 | `db_models/phones_dao.py` | CRUD for `phones` table (flexible list) | `tests/test_phones_dao.py` |
| 11 | `db_models/notes_dao.py` | CRUD for `notes` table | `tests/test_notes_dao.py` |
| 12 | `db_models/stages_dao.py` | CRUD for `pipeline_stages` + custom stage insertion | `tests/test_stages_dao.py` |
| 13 | `db_models/settings_dao.py` | CRUD for `settings` table (key-value store) | `tests/test_settings_dao.py` |

**Reads**: `db_models/schema.py` (table definitions), `PATTERNS.md` (Pattern 2 for DAO structure), `ERROR_CATALOG.md` (error codes for duplicates, not found)  
**Uses fixture**: `test_db` from `tests/conftest.py`  
**Exit criteria**: All CRUD operations tested — insert, get, update, delete, edge cases (duplicate, missing). INDEX updated.

---

### Agent C (continued): Frontend JS

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 14 | `ui_static/js/dashboard.js` | All AJAX calls, modals, navigation, auto-save, toasts | — |

**Reads**: `API_CONTRACT.md` (exact endpoint shapes), `PATTERNS.md` (Pattern 5 for AJAX, Pattern 6 for toasts), `ERROR_CATALOG.md` (error code handling)  
**Exit criteria**: All API endpoints from `API_CONTRACT.md` have corresponding fetch calls. SMS modal with template merge built. INDEX updated.

---

## Wave 3 — Services (Depends on Wave 1 + Wave 2)

> **2 agents run simultaneously. Both depend on DAOs from Wave 2.**

### Agent E: Business Services

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 15 | `svc_triage/engine.py` | 4-tier scoring, flag assignment, sort logic | `tests/test_triage_engine.py` |
| 16 | `svc_callrail/sms_client.py` | `send_sms()` via CallRail V3 API | `tests/test_sms_client.py` |
| 17 | `svc_crawler/controller.py` | Start/stop/status stubs with state management | `tests/test_crawler_controller.py` |

**Reads**: `GLOSSARY.md` (triage tier definitions, flag strings), `ERROR_CATALOG.md` (CallRail + crawler error codes), `PATTERNS.md` (Pattern 4 for API client), `API_CONTRACT.md` (response shapes)  
**Uses**: `svc_triage/validators.py` (from Wave 1), `db_models/settings_dao.py` (from Wave 2)  
**Exit criteria**: Triage engine tested with records hitting all 4 tiers. SMS client tested with mocked HTTP. Crawler stubs return proper status shapes. INDEX updated.

---

### Agent F: Seed Data

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 18 | `data_seed/sample_records.py` | 8 realistic records across all 4 tiers, `seed()` function | `tests/test_sample_records.py` |

**Reads**: `GLOSSARY.md` (injury codes, counties, flag strings), `data_seed/ohio_counties.py` (from Wave 1)  
**Uses**: `db_models/records_dao.py`, `db_models/phones_dao.py`, `db_models/stages_dao.py` (from Wave 2)  
**Exit criteria**: `seed()` inserts 8 records with phones. Running it twice doesn't crash (handles duplicates). At least 2 records per tier. INDEX updated.

---

## Wave 4 — Application Layer (Depends on All Previous Waves)

> **1 agent. Wires everything together.**

### Agent G: Flask App + Routes

| # | File | Purpose | Test File |
|---|------|---------|-----------|
| 19 | `app.py` | Flask factory, all routes, auth decorator, static/template config | `tests/test_routes.py` |

**Reads**: `API_CONTRACT.md` (every route's exact request/response), `ERROR_CATALOG.md` (every error response), `PATTERNS.md` (Pattern 1 for route handlers)  
**Uses**: Everything from Waves 1-3  
**Exit criteria**: Every endpoint from `API_CONTRACT.md` implemented and tested. Auth flow tested (login, logout, protected routes). Uses `authed_client` fixture from `tests/conftest.py`. INDEX updated.

---

## Wave 5 — Integration & Polish (Depends on Wave 4)

> **1 agent. Final validation.**

### Agent H: Integration

| # | Task | Command |
|---|------|---------|
| 20 | Install dependencies | `pip install -r requirements.txt` |
| 21 | Seed the database | `python -c "from data_seed.sample_records import seed; seed()"` |
| 22 | Run full test suite with coverage | `python -m pytest tests/ -v --cov=. --cov-report=term-missing` |
| 23 | Verify 100% coverage | All files show 100% in coverage report |
| 24 | Start the server | `python app.py` |
| 25 | Visual QA | Login → leads load → click detail → add note → change stage → SMS modal |
| 26 | Update all docs | INDEX.md statuses, CHANGELOG.md entry |

**Exit criteria**: Full test suite green. Coverage at 100%. App runs. All 4 tiers visible in leads. Right sidebar works. SMS modal renders.

---

## Parallel Execution Summary

```
Time ──────────────────────────────────────────────────────▶

Wave 1  [A: Config+Schema] [B: Pure Logic ] [C: CSS+HTML ──────]
         ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓  ▓▓▓▓▓▓▓▓▓▓▓▓▓   ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
                          ╲╱              ╲╱
Wave 2      [D: All DAOs ─────────────────]  [C: Frontend JS ──]
             ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓   ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
                                         ╲╱
Wave 3          [E: Services ──────────]  [F: Seed Data]
                 ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓   ▓▓▓▓▓▓▓▓▓▓▓▓
                                       ╲╱
Wave 4              [G: App + Routes ──────────]
                     ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
                                              │
Wave 5                  [H: Integration + QA ──────]
                         ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓

Total agents spawned: 8  (max 3 concurrent in Wave 1)
```

---

## Agent Instruction Template

When spawning each agent, include this preamble:

```
You are working on the Ohio DPS Crash Dashboard project.

BEFORE writing any code, read these files in order:
1. AGENT.md — mandatory procedures
2. INDEX.md — file registry (update when done)
3. BUILD_ORDER.md — your wave assignment
4. [wave-specific docs listed in the agent's "Reads" section]

After completing your files:
1. Run your tests: python -m pytest tests/test_{file}.py -v
2. Update INDEX.md test status from 🟡 to ✅
3. Update CHANGELOG.md with your changes
4. Report completion
```

---

## Cross-Agent Data Contracts

Agents in the same wave never need to read each other's code. Agents in later waves read outputs from earlier waves through these contracts:

| Producer (Wave) | Consumer (Wave) | Contract Document |
|-----------------|-----------------|-------------------|
| Agent A schema.py (W1) | Agent D DAOs (W2) | Table DDL in `db_models/schema.py` |
| Agent B validators.py (W1) | Agent E engine.py (W3) | Function signatures in `svc_triage/validators.py` |
| Agent D DAOs (W2) | Agent E services (W3) | DAO function signatures in `db_models/*_dao.py` |
| Agent D DAOs (W2) | Agent F seed (W3) | DAO function signatures in `db_models/*_dao.py` |
| All backend (W1-3) | Agent G app.py (W4) | `API_CONTRACT.md` + actual module imports |
| All backend (W1-3) | Agent C frontend (W1-2) | `API_CONTRACT.md` only (no Python reads) |
