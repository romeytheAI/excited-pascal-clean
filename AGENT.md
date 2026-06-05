# 🤖 AGENT RULES

> Read this file. Follow every rule. No exceptions.

## File Placement

| If the file does... | Put it in | Name it |
|---------------------|-----------|---------|
| Loads env vars / config | `_config/` | `settings.py` |
| Defines DB tables | `db_models/` | `schema.py` |
| CRUD for one DB table | `db_models/` | `{table}_dao.py` |
| Pure business logic | `svc_triage/` | `engine.py` or `validators.py` |
| External HTTP calls | `svc_callrail/` | `sms_client.py` |
| SMS text templates | `svc_callrail/` | `templates.py` |
| Crawler logic | `svc_crawler/` | `controller.py` |
| Sample/seed data | `data_seed/` | `sample_records.py` |
| HTML templates | `ui_templates/` | `{page}.html` |
| CSS stylesheets | `ui_static/css/` | `style.css` |
| JavaScript | `ui_static/js/` | `dashboard.js` |
| Tests | `tests/` | `test_{source_file}.py` |

## Import Rules

| This module... | Can import from... | CANNOT import from... |
|----------------|--------------------|-----------------------|
| `app.py` | `_config/`, `db_models/`, `svc_*/` | — |
| `svc_*/` | `_config/`, `db_models/` | other `svc_*/` modules |
| `db_models/` | `_config/` | `svc_*/` |
| `data_seed/` | `db_models/` | `svc_*/` |
| `tests/` | anything | — |

## After Writing ANY File

```
1. Write test file: tests/test_{filename}.py
2. Run: python -m pytest tests/test_{filename}.py -v
3. All tests pass? Update INDEX.md status to ✅
4. Add entry to CHANGELOG.md
```

## Response Envelope (All API Routes)

```python
# Success
return jsonify({"ok": True, "data": {...}}), 200

# Error — code must be from ERROR_CATALOG.md
return jsonify({"ok": False, "error": "CODE", "message": "..."}), 4xx
```

## Domain Terms

| Term | Meaning |
|------|---------|
| Unit 1 | At-fault driver. `unit=1` in phones table. |
| Unit 2 | Innocent driver. `unit=2` in phones table. |
| Injury A | Fatal/incapacitating. Highest severity. |
| Injury B | Non-incapacitating visible injury. |
| Injury C | Possible injury, complaint of pain. |
| Tier 1 Critical | Injury A + valid phone + insured target |
| Tier 2 Hot | Valid phone + insured target (any injury) |
| Tier 3 Warm | Has phone OR insured target (not both) |
| Tier 4 Cold | No phone AND no insured target |
| Flag: "Passenger/Third-Party Recovery Viable" | Unit 1 (at-fault) is insured |
| Flag: "Standard Liability Target Confirmed" | Unit 2 (innocent) is insured |

## Pipeline Stages (Default Order)

`New Lead` → `Contacted` → `Consultation Scheduled` → `Retained` → `Closed`

Users can insert custom stages at any position.

## CSS Design Tokens

```
--bg-darkest: #0d0d0d    --accent: #d4a017        --tier-critical: #dc3545
--bg-dark: #1a1a1a       --accent-light: #f5c518   --tier-hot: #d4a017
--bg-card: #2a2a2a       --accent-dark: #b8860b    --tier-warm: #ffc107
--bg-hover: #333         --text-primary: #e8e8e8   --tier-cold: #6c757d
--bg-glass: rgba(42,42,42,0.7)  --text-secondary: #999  --success: #28a745
Font: Inter from Google Fonts
```
