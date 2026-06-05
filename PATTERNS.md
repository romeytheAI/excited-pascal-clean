# 🧩 PATTERNS — Standard Code Patterns

> **Rule**: When building a new file, copy the relevant pattern from here.  
> Don't reinvent response formats, error handling, or DB access. Paste and adapt.

---

## Pattern 1: Flask Route Handler (API)

```python
from flask import request, jsonify, session
from functools import wraps

def login_required(f):
    """Decorator: redirects to login if no active session."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user' not in session:
            return jsonify({"ok": False, "error": "UNAUTHORIZED", "message": "Login required"}), 401
        return f(*args, **kwargs)
    return decorated

def success_response(data, status=200):
    """Standard success envelope."""
    return jsonify({"ok": True, "data": data}), status

def error_response(code, message, status=400):
    """Standard error envelope. Code must exist in ERROR_CATALOG.md."""
    return jsonify({"ok": False, "error": code, "message": message}), status
```

Usage:
```python
@app.route('/api/records/<int:record_id>', methods=['GET'])
@login_required
def get_record(record_id):
    record = records_dao.get_by_id(record_id)
    if not record:
        return error_response("NOT_FOUND", f"Record {record_id} not found", 404)
    return success_response(record)
```

---

## Pattern 2: DAO File (Database Access)

```python
"""
Data Access Object for {table_name} table.
See: db_models/schema.py for table definition.
See: INDEX.md for file registry.
"""
import sqlite3
from db_models.schema import get_db_path

def get_connection():
    """Get a SQLite connection with row factory."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def insert(data: dict) -> int:
    """Insert a row. Returns the new row ID."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO {table} ({columns}) VALUES ({placeholders})",
            tuple(data.values())
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()

def get_by_id(row_id: int) -> dict | None:
    """Get a single row by ID. Returns None if not found."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_all() -> list[dict]:
    """Get all rows."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM {table} ORDER BY id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

def update(row_id: int, data: dict) -> bool:
    """Update a row. Returns True if row existed."""
    conn = get_connection()
    try:
        set_clause = ", ".join(f"{k} = ?" for k in data.keys())
        cursor = conn.execute(
            f"UPDATE {{table}} SET {set_clause} WHERE id = ?",
            (*data.values(), row_id)
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()

def delete(row_id: int) -> bool:
    """Delete a row. Returns True if row existed."""
    conn = get_connection()
    try:
        cursor = conn.execute("DELETE FROM {table} WHERE id = ?", (row_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()
```

---

## Pattern 3: Test File

```python
"""
Tests for: {folder}/{filename}.py
Coverage target: 100% of public functions and branches.
"""
import pytest
import os
import tempfile
from {package}.{module} import {functions}

@pytest.fixture
def test_db(tmp_path):
    """Create a temporary test database."""
    db_path = tmp_path / "test.db"
    os.environ["DB_PATH"] = str(db_path)
    from db_models.schema import init_db
    init_db()
    yield db_path
    # Cleanup happens automatically with tmp_path

class TestFunctionName:
    """Tests for function_name()"""

    def test_returns_expected_on_valid_input(self, test_db):
        result = function_name(valid_input)
        assert result == expected

    def test_returns_none_on_missing(self, test_db):
        result = function_name(999)
        assert result is None

    def test_raises_on_invalid_input(self):
        with pytest.raises(ValueError, match="specific message"):
            function_name(bad_input)

    def test_handles_empty_input(self):
        result = function_name("")
        assert result == default_value

    def test_handles_duplicate(self, test_db):
        function_name(data)
        with pytest.raises(sqlite3.IntegrityError):
            function_name(data)  # same data again
```

---

## Pattern 4: External API Client

```python
"""
Client for {Service Name} API.
Endpoint docs: {url}
See: ERROR_CATALOG.md for error codes.
"""
import requests
from _config.settings import get_setting

TIMEOUT_SECONDS = 10

def send_request(endpoint: str, payload: dict) -> dict:
    """
    Send a POST to the API.
    Returns: {"ok": True, "data": response_json} or {"ok": False, "error": code, "message": msg}
    """
    api_key = get_setting("api_key")
    if not api_key:
        return {"ok": False, "error": "NOT_CONFIGURED", "message": "Set API credentials in Settings"}

    try:
        resp = requests.post(
            endpoint,
            json=payload,
            headers={
                "Authorization": f"Token token=\"{api_key}\"",
                "Content-Type": "application/json"
            },
            timeout=TIMEOUT_SECONDS
        )

        if resp.status_code >= 400:
            return {
                "ok": False,
                "error": "API_ERROR",
                "message": f"API returned {resp.status_code}: {resp.text[:200]}"
            }

        return {"ok": True, "data": resp.json()}

    except requests.Timeout:
        return {"ok": False, "error": "API_TIMEOUT", "message": "Request timed out"}
    except requests.RequestException as e:
        return {"ok": False, "error": "API_ERROR", "message": str(e)}
```

---

## Pattern 5: Frontend AJAX Call (JavaScript)

```javascript
/**
 * Standard API call wrapper.
 * Handles auth errors, shows toasts, returns parsed data.
 */
async function api(method, url, body = null) {
    const opts = {
        method,
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin'
    };
    if (body) opts.body = JSON.stringify(body);

    const resp = await fetch(url, opts);
    const data = await resp.json();

    if (!data.ok) {
        showToast(data.message, 'error');
        if (data.error === 'UNAUTHORIZED') {
            window.location.href = '/login';
        }
        return null;
    }

    return data.data;
}

// Usage:
// const leads = await api('GET', '/api/leads');
// const result = await api('POST', '/api/records', recordData);
// const updated = await api('PUT', `/api/records/${id}/stage`, { stage: 'Contacted' });
```

---

## Pattern 6: Toast Notification (JavaScript)

```javascript
/**
 * Show a temporary notification.
 * @param {string} message - Text to display
 * @param {'success'|'error'|'info'} type - Toast style
 */
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    document.getElementById('toast-container').appendChild(toast);

    requestAnimationFrame(() => toast.classList.add('toast-visible'));

    setTimeout(() => {
        toast.classList.remove('toast-visible');
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}
```

---

## Design Tokens (CSS Variables)

```css
:root {
    /* Base */
    --bg-darkest:     #0d0d0d;
    --bg-dark:        #1a1a1a;
    --bg-card:        #2a2a2a;
    --bg-hover:       #333333;
    --bg-glass:       rgba(42, 42, 42, 0.7);

    /* Accent — Amber/Gold */
    --accent:         #d4a017;
    --accent-light:   #f5c518;
    --accent-dark:    #b8860b;
    --accent-glow:    rgba(212, 160, 23, 0.3);

    /* Text */
    --text-primary:   #e8e8e8;
    --text-secondary: #999999;
    --text-muted:     #666666;

    /* Triage Tiers */
    --tier-critical:  #dc3545;
    --tier-hot:       #d4a017;
    --tier-warm:      #ffc107;
    --tier-cold:      #6c757d;

    /* Status */
    --success:        #28a745;
    --error:          #dc3545;
    --info:           #17a2b8;

    /* Spacing */
    --space-xs:       4px;
    --space-sm:       8px;
    --space-md:       16px;
    --space-lg:       24px;
    --space-xl:       32px;

    /* Border radius */
    --radius-sm:      6px;
    --radius-md:      10px;
    --radius-lg:      16px;

    /* Shadows */
    --shadow-card:    0 4px 24px rgba(0, 0, 0, 0.4);
    --shadow-glow:    0 0 20px var(--accent-glow);

    /* Transitions */
    --transition-fast:   150ms ease;
    --transition-normal: 250ms ease;
    --transition-slow:   400ms ease;

    /* Font */
    --font-family:    'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    --font-size-xs:   0.75rem;
    --font-size-sm:   0.875rem;
    --font-size-base: 1rem;
    --font-size-lg:   1.125rem;
    --font-size-xl:   1.5rem;
    --font-size-2xl:  2rem;

    /* Layout */
    --sidebar-width:  240px;
    --detail-width:   340px;
}
```

> **Copy these tokens into `ui_static/css/style.css` as the first block.**  
> Reference tokens with `var(--token-name)` — never hardcode colors or spacing.
