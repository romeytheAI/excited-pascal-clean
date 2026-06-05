# 📡 API CONTRACT

> **Rule**: Every API endpoint MUST be documented here BEFORE the route is implemented.  
> Frontend JS reads this to know what to send/expect. Backend reads this to know what to build.  
> **No reading each other's code. Read this file.**

---

## Authentication

All `/api/*` routes require an active Flask session (login as Erika).  
Unauthenticated requests return `401`:

```json
{ "error": "unauthorized", "message": "Login required" }
```

---

## Standard Response Envelope

Every API response uses this shape:

```json
// Success
{
  "ok": true,
  "data": { ... }
}

// Error
{
  "ok": false,
  "error": "ERROR_CODE",
  "message": "Human-readable explanation"
}
```

---

## Endpoints

### POST `/login`

**Purpose**: Authenticate user session.

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `username` | string | ✅ | Case-insensitive |
| `password` | string | ✅ | |

**Request**:
```json
{ "username": "Erika", "password": "1234" }
```

**Response (200)**:
```json
{ "ok": true, "data": { "user": "Erika", "redirect": "/dashboard" } }
```

**Response (401)**:
```json
{ "ok": false, "error": "AUTH_FAILED", "message": "Invalid credentials" }
```

---

### GET `/api/leads`

**Purpose**: Return all crash records sorted by triage tier (1→4), then injury severity.

**Query Params**:

| Param | Type | Default | Notes |
|-------|------|---------|-------|
| `tier` | int | (all) | Filter to specific tier: 1, 2, 3, or 4 |
| `county` | string | (all) | Filter by county name |
| `stage` | string | (all) | Filter by pipeline stage |

**Response (200)**:
```json
{
  "ok": true,
  "data": {
    "total": 8,
    "counts": { "critical": 2, "hot": 2, "warm": 2, "cold": 2 },
    "records": [
      {
        "id": 1,
        "report_id": "OH-2026-001234",
        "crash_date": "2026-05-15",
        "county": "Franklin",
        "unit1_insurance": "State Farm",
        "unit2_insurance": null,
        "circumstances_code": "01",
        "injury_code": "A",
        "triage_tier": 1,
        "triage_flags": ["Passenger/Third-Party Recovery Viable"],
        "pipeline_stage": "New Lead",
        "phones": [
          { "id": 1, "unit": 1, "label": "Cell", "number": "6145551234", "sms_status": null },
          { "id": 2, "unit": 2, "label": "Home", "number": "6145555678", "sms_status": "sent" }
        ],
        "created_at": "2026-05-20T14:30:00Z"
      }
    ]
  }
}
```

---

### POST `/api/records`

**Purpose**: Create a new crash record with phones.

**Request**:
```json
{
  "report_id": "OH-2026-001234",
  "crash_date": "2026-05-15",
  "county": "Franklin",
  "unit1_insurance": "State Farm",
  "unit2_insurance": null,
  "circumstances_code": "01",
  "injury_code": "A",
  "phones": [
    { "unit": 1, "label": "Cell", "number": "6145551234" },
    { "unit": 2, "label": "Home", "number": "6145555678" }
  ]
}
```

**Response (201)**:
```json
{
  "ok": true,
  "data": {
    "id": 9,
    "report_id": "OH-2026-001234",
    "triage_tier": 1,
    "triage_flags": ["Passenger/Third-Party Recovery Viable"]
  }
}
```

**Response (409)** — duplicate report_id:
```json
{ "ok": false, "error": "DUPLICATE_REPORT", "message": "Report OH-2026-001234 already exists" }
```

---

### POST `/api/upload`

**Purpose**: Bulk upload crash records from CSV or JSON file.

**Request**: `multipart/form-data` with field `file` (`.csv` or `.json`).

**CSV Column Headers** (must match exactly):
```
report_id,crash_date,county,unit1_insurance,unit2_insurance,circumstances_code,injury_code,phone_unit1_cell,phone_unit1_home,phone_unit2_cell,phone_unit2_home
```

**Response (200)**:
```json
{
  "ok": true,
  "data": {
    "imported": 5,
    "skipped": 1,
    "errors": [
      { "row": 3, "report_id": "OH-2026-000999", "reason": "DUPLICATE_REPORT" }
    ]
  }
}
```

---

### GET `/api/records/<id>`

**Purpose**: Get full detail for one crash record including phones, notes, pipeline stage.

**Response (200)**:
```json
{
  "ok": true,
  "data": {
    "id": 1,
    "report_id": "OH-2026-001234",
    "crash_date": "2026-05-15",
    "county": "Franklin",
    "unit1_insurance": "State Farm",
    "unit2_insurance": null,
    "circumstances_code": "01",
    "injury_code": "A",
    "triage_tier": 1,
    "triage_flags": ["Passenger/Third-Party Recovery Viable"],
    "pipeline_stage": "New Lead",
    "phones": [ ... ],
    "notes": [
      { "id": 1, "content": "Called, no answer", "created_at": "2026-06-01T09:05:00Z" }
    ],
    "created_at": "2026-05-20T14:30:00Z"
  }
}
```

**Response (404)**:
```json
{ "ok": false, "error": "NOT_FOUND", "message": "Record 99 not found" }
```

---

### PUT `/api/records/<id>/stage`

**Purpose**: Advance or set the pipeline stage for a record.

**Request**:
```json
{ "stage": "Contacted" }
```

**Response (200)**:
```json
{ "ok": true, "data": { "id": 1, "pipeline_stage": "Contacted" } }
```

**Response (400)** — invalid stage:
```json
{ "ok": false, "error": "INVALID_STAGE", "message": "Stage 'Foo' does not exist" }
```

---

### POST `/api/records/<id>/notes`

**Purpose**: Add a timestamped note to a case.

**Request**:
```json
{ "content": "Left voicemail, will follow up Thursday" }
```

**Response (201)**:
```json
{
  "ok": true,
  "data": { "id": 5, "content": "Left voicemail, will follow up Thursday", "created_at": "2026-06-01T09:30:00Z" }
}
```

---

### GET `/api/records/<id>/notes`

**Purpose**: Get all notes for a record, newest first.

**Response (200)**:
```json
{
  "ok": true,
  "data": [
    { "id": 5, "content": "Left voicemail", "created_at": "2026-06-01T09:30:00Z" },
    { "id": 3, "content": "Initial review", "created_at": "2026-06-01T09:05:00Z" }
  ]
}
```

---

### POST `/api/records/<id>/view`

**Purpose**: Mark a record as viewed (adds to history).

**Response (200)**:
```json
{ "ok": true }
```

---

### GET `/api/history`

**Purpose**: Get previously viewed records, most recent first.

**Response (200)**:
```json
{
  "ok": true,
  "data": [
    { "record_id": 1, "report_id": "OH-2026-001234", "viewed_at": "2026-06-01T09:30:00Z" }
  ]
}
```

---

### POST `/api/sms/send`

**Purpose**: Send SMS via CallRail.

**Request**:
```json
{
  "phone_id": 1,
  "record_id": 1,
  "message": "Hi, this is regarding crash report OH-2026-001234..."
}
```

**Response (200)**:
```json
{
  "ok": true,
  "data": { "callrail_id": "abc123", "status": "sent", "sent_at": "2026-06-01T09:31:00Z" }
}
```

**Response (502)** — CallRail API error:
```json
{ "ok": false, "error": "CALLRAIL_ERROR", "message": "CallRail returned 401: Invalid API key" }
```

**Response (400)** — missing credentials:
```json
{ "ok": false, "error": "CALLRAIL_NOT_CONFIGURED", "message": "Set CallRail credentials in Settings" }
```

---

### GET `/api/settings`

**Purpose**: Get current app settings (API keys masked).

**Response (200)**:
```json
{
  "ok": true,
  "data": {
    "callrail_api_key": "****a1b2",
    "callrail_account_id": "123456789",
    "callrail_tracking_number": "+16145551000",
    "sms_template": "Hi, this is regarding crash report {{report_id}}..."
  }
}
```

---

### PUT `/api/settings`

**Purpose**: Update app settings.

**Request** (partial update — only send fields you're changing):
```json
{
  "callrail_api_key": "new_key_here",
  "sms_template": "Updated template text {{report_id}} {{county}}"
}
```

**Response (200)**:
```json
{ "ok": true, "data": { "updated": ["callrail_api_key", "sms_template"] } }
```

---

### GET `/api/pipeline-stages`

**Purpose**: List all pipeline stages in order.

**Response (200)**:
```json
{
  "ok": true,
  "data": [
    { "id": 1, "name": "New Lead", "sort_order": 1, "is_default": true },
    { "id": 2, "name": "Contacted", "sort_order": 2, "is_default": true },
    { "id": 3, "name": "Consultation Scheduled", "sort_order": 3, "is_default": true },
    { "id": 4, "name": "Retained", "sort_order": 4, "is_default": true },
    { "id": 5, "name": "Closed", "sort_order": 5, "is_default": true }
  ]
}
```

---

### POST `/api/pipeline-stages`

**Purpose**: Add a custom pipeline stage.

**Request**:
```json
{ "name": "Under Review", "after_stage_id": 2 }
```
Inserts the new stage after the specified stage, re-ordering subsequent stages.

**Response (201)**:
```json
{ "ok": true, "data": { "id": 6, "name": "Under Review", "sort_order": 3, "is_default": false } }
```

---

### GET `/api/crawler/status`

**Purpose**: Get crawler state (stubbed).

**Response (200)**:
```json
{
  "ok": true,
  "data": { "running": false, "interval_minutes": 30, "last_run": null, "records_found": 0 }
}
```

---

### POST `/api/crawler/start`

**Purpose**: Start the crawler (stubbed).

**Request**:
```json
{ "interval_minutes": 30 }
```

**Response (200)**:
```json
{ "ok": true, "data": { "running": true, "interval_minutes": 30, "message": "Crawler started (stub)" } }
```

---

### POST `/api/crawler/stop`

**Purpose**: Stop the crawler (stubbed).

**Response (200)**:
```json
{ "ok": true, "data": { "running": false, "message": "Crawler stopped (stub)" } }
```

---

## SMS Template Merge Fields

Available merge fields for SMS templates:

| Field | Replaced With | Example |
|-------|--------------|---------|
| `{{report_id}}` | Record's report ID | OH-2026-001234 |
| `{{crash_date}}` | Formatted crash date | May 15, 2026 |
| `{{county}}` | County name | Franklin |
| `{{injury_code}}` | Injury severity letter | A |
