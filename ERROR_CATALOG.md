# ❌ ERROR CATALOG

> **Rule**: Every error code used in the app MUST be defined here.  
> Backend raises these codes. Frontend displays messages from this list.  
> **No inventing error strings inline. Look up the code here, use it exactly.**

---

## Error Code Format

All error codes are UPPER_SNAKE_CASE strings. They appear in the API response envelope:

```json
{ "ok": false, "error": "ERROR_CODE", "message": "Human-readable message" }
```

---

## Authentication Errors

| Code | HTTP Status | Message | When |
|------|-------------|---------|------|
| `AUTH_FAILED` | 401 | Invalid credentials | Wrong username or password |
| `SESSION_EXPIRED` | 401 | Session expired, please log in again | Flask session timed out |
| `UNAUTHORIZED` | 401 | Login required | Hit a protected route without session |

---

## Record Errors

| Code | HTTP Status | Message Template | When |
|------|-------------|-----------------|------|
| `NOT_FOUND` | 404 | Record {id} not found | GET/PUT/POST on nonexistent record |
| `DUPLICATE_REPORT` | 409 | Report {report_id} already exists | Insert with duplicate report_id |
| `INVALID_RECORD` | 400 | Missing required field: {field} | POST /api/records with missing data |
| `INVALID_INJURY_CODE` | 400 | Injury code must be A, B, or C | Invalid injury_code value |
| `INVALID_PHONE` | 400 | Phone number format invalid: {number} | Unrecognizable phone format |

---

## Pipeline Errors

| Code | HTTP Status | Message Template | When |
|------|-------------|-----------------|------|
| `INVALID_STAGE` | 400 | Stage '{name}' does not exist | PUT stage with unknown stage name |
| `DUPLICATE_STAGE` | 409 | Stage '{name}' already exists | POST new stage with existing name |
| `STAGE_IN_USE` | 409 | Cannot delete stage '{name}': {n} records assigned | Delete stage that has records |

---

## CallRail Errors

| Code | HTTP Status | Message Template | When |
|------|-------------|-----------------|------|
| `CALLRAIL_NOT_CONFIGURED` | 400 | Set CallRail credentials in Settings | API key or account ID missing |
| `CALLRAIL_AUTH_ERROR` | 502 | CallRail returned 401: Invalid API key | Bad API key |
| `CALLRAIL_ERROR` | 502 | CallRail returned {status}: {body} | Any non-2xx from CallRail |
| `CALLRAIL_TIMEOUT` | 504 | CallRail request timed out | Network timeout |
| `SMS_SEND_FAILED` | 502 | Failed to send SMS to {number}: {reason} | SMS-specific failure |

---

## Upload Errors

| Code | HTTP Status | Message Template | When |
|------|-------------|-----------------|------|
| `INVALID_FILE_TYPE` | 400 | File must be .csv or .json | Wrong file extension |
| `PARSE_ERROR` | 400 | Failed to parse file: {reason} | Malformed CSV/JSON |
| `MISSING_COLUMNS` | 400 | Missing required columns: {columns} | CSV missing required headers |
| `EMPTY_FILE` | 400 | Uploaded file contains no records | File parses but has 0 rows |

---

## Crawler Errors (Stubbed)

| Code | HTTP Status | Message Template | When |
|------|-------------|-----------------|------|
| `CRAWLER_NOT_IMPLEMENTED` | 501 | Crawler engine not yet implemented | Start crawler before backend exists |
| `CRAWLER_ALREADY_RUNNING` | 409 | Crawler is already running | Start when already started |
| `CRAWLER_NOT_RUNNING` | 409 | Crawler is not running | Stop when already stopped |

---

## Settings Errors

| Code | HTTP Status | Message Template | When |
|------|-------------|-----------------|------|
| `INVALID_SETTING` | 400 | Unknown setting: {key} | PUT with unrecognized key |
| `INVALID_PHONE_FORMAT` | 400 | Tracking number must be E.164 format | Bad tracking number format |

---

## Usage in Code

### Backend (Python)
```python
# In route handlers — use the error() helper
from utils import error_response

return error_response("DUPLICATE_REPORT", f"Report {report_id} already exists", 409)
```

### Frontend (JavaScript)
```javascript
// In AJAX handlers — check response.error code
if (!data.ok) {
    showToast(data.message, 'error');
    // Optionally handle specific codes:
    if (data.error === 'CALLRAIL_NOT_CONFIGURED') {
        openSettingsPanel();
    }
}
```
