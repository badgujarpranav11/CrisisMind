# CrisisMind 3.0 — Database Backup & Recovery Procedure
## Operational Runbook (Phase 8)

**Target Store:** SQLite 3 (WAL Mode Enabled)  
**Default Path:** `backend/crisismind.db` (configurable via `CRISIS_DB_PATH`)  
**Safety Policy:** Zero-downtime online snapshots via SQLite native backup API.

---

### 1. Overview & Architecture

CrisisMind 3.0 uses SQLite in Write-Ahead Logging (WAL) mode for local data persistence. Because file-level copies (`cp` or `copy`) while the server is actively writing can produce corrupt database images, CrisisMind provides automated scripts utilizing the official `sqlite3.Connection.backup()` API.

This API:
- Performs atomic, point-in-time database snapshotting.
- Operates safely while the FastAPI application is serving concurrent traffic.
- Never locks concurrent writers or blocks HTTP request processing.
- Automatically performs a post-backup `PRAGMA integrity_check`.

---

### 2. Performing an Online Backup

Run the automated backup utility from the project root:

```bash
# On Linux / macOS / Docker:
python backend/scripts/backup_db.py

# On Windows (PowerShell):
python backend\scripts\backup_db.py
```

#### Custom Source or Destination:
```bash
python backend/scripts/backup_db.py --source /var/data/crisismind.db --dest-dir /var/backups/crisismind
```

#### Output Verification:
```text
[OK] Database backup created successfully:
     Path:      .../backend/backups/crisismind_backup_20261102_183700.db
     Size:      258,048 bytes
     SHA256:    ee56b96044bc79ac4e8538ba9036cba1955f9cc269dc4fe3cc50f8f4b51aefc1
     Integrity: ok
     Tables:    16
     Records:   {'incidents': 33, 'incident_reviews': 33, 'resources': 19, 'volunteers': 4, 'users': 2}
```

---

### 3. Verifying a Backup (Dry-Run Verification)

To verify that an existing backup file is valid and queryable **without altering any production database**:

```bash
python backend/scripts/restore_db.py backend/backups/crisismind_backup_20261102_183700.db
```

This unpacks the database into an isolated temporary workspace, executes `PRAGMA integrity_check`, verifies the schema tables and indices, counts records, and securely removes the temporary copy upon completion.

---

### 4. Restoring a Database

#### Safe Restoration to a New Location:
```bash
python backend/scripts/restore_db.py backend/backups/crisismind_backup_20261102_183700.db --target /path/to/restored_crisismind.db
```

#### In-Place Production Restoration Procedure:
1. **Stop the Application Server:**
   ```bash
   # On Windows:
   stop_crisismind.bat
   # Or terminate the uvicorn / docker service
   ```

2. **Archive the Current Live Database:**
   ```bash
   cp backend/crisismind.db backend/crisismind.db.pre_restore_archive
   ```

3. **Execute Forced Restoration:**
   ```bash
   python backend/scripts/restore_db.py backend/backups/crisismind_backup_20261102_183700.db --target backend/crisismind.db --force
   ```

4. **Verify Live Database Integrity:**
   ```bash
   python -c "import sqlite3; conn = sqlite3.connect('backend/crisismind.db'); print(conn.execute('PRAGMA integrity_check;').fetchall()); conn.close()"
   ```

5. **Restart Application Services:**
   ```bash
   start_crisismind.bat
   ```

---

### 5. Automated Backup Schedule (Cron / Windows Task Scheduler)

#### Linux (Daily at 02:00 UTC):
```cron
0 2 * * * cd /opt/crisismind && python3 backend/scripts/backup_db.py --quiet >> /var/log/crisismind_backup.log 2>&1
```

#### Retention Policy:
Keep:
- Hourly backups for 24 hours.
- Daily backups for 30 days.
- Weekly backups for 12 weeks.

---

### 6. Emergency Recovery Checklist

- [ ] Confirm the backup file has passed `PRAGMA integrity_check`.
- [ ] Confirm SHA256 checksum matches storage manifests.
- [ ] Ensure application server is stopped before overwriting the primary database file.
- [ ] Validate schema migrations and table indices post-restore.
- [ ] Verify `/api/v3/monitoring/readiness` returns HTTP 200 before routing user traffic.
