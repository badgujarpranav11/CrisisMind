# CRISISMIND 3.0 — DATABASE DOCUMENTATION & SCHEMA SPECIFICATION
## Relational Schema, Indexing Strategy & Backup Operations

**Project:** CrisisMind 3.0  
**Team:** ResQGrid (Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke)  
**Database Engine:** SQLite 3 (Write-Ahead Logging / WAL Mode)  
**Database File:** `backend/crisismind.db`  
**Total Tables:** 16 Relational Tables  
**Total Indices:** 20 B-Tree Indices  

> [!NOTE]
> **Research & Educational Prototype Notice:** CrisisMind 3.0 is an academic and educational engineering prototype. Database schemas and sample incident datasets serve demonstration, testing, and research evaluation purposes. They do not connect to municipal dispatch mainframes, 911/112 telecommunication switches, or live emergency services.

---

## 1. Database Architecture & Concurrency Model

CrisisMind 3.0 operates on SQLite 3 configured for high-concurrency read/write environments:

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;
```

### Why WAL (Write-Ahead Logging)?
- **Non-Blocking Reads:** Readers do not block writers, and writers do not block readers. During disaster spikes when multiple citizen reports arrive simultaneously, public tracking requests and coordinator dashboard queries execute concurrently without contention.
- **Atomic Commits:** Changes are written sequentially into the `-wal` companion file before being checkpointed back to the primary `.db` container file, providing high resilience against database corruption during unexpected process termination.

---

## 2. Comprehensive Table Catalog

### 2.1 Table: `incidents` (Dynamic Demonstration & Test Records)
Central table storing reported disaster events from citizens, operators, and panic buttons.

> [!IMPORTANT]
> **Demonstration and Test Data Composition:** Records in `incidents` represent a dynamic mixture of developer integration test submissions, demonstration seed scenarios, and manual citizen portal entries created during development and validation. They do NOT represent real-world disaster casualties, live emergency calls, or verified historical crisis records.

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique incident identifier |
| `location` | `TEXT` | `NOT NULL` | Textual description or reverse-geocoded address |
| `latitude` | `REAL` | `CHECK(latitude BETWEEN -90 AND 90)` | WGS-84 latitude |
| `longitude` | `REAL` | `CHECK(longitude BETWEEN -180 AND 180)`| WGS-84 longitude |
| `description` | `TEXT` | `NOT NULL` | Citizen description of the emergency |
| `disaster` | `TEXT` | `NOT NULL` | Category: Flood, Fire, Earthquake, Landslide, Storm |
| `crisis_score` | `INTEGER` | `DEFAULT 0` | Calculated deterministic priority score (0–100) |
| `severity` | `TEXT` | `DEFAULT 'Low'` | Risk band: `Low`, `Medium`, `High`, `Critical` |
| `factors` | `TEXT` | | JSON string of explainability trigger tags |
| `explanation` | `TEXT` | | Plain-English summary of triage calculation |
| `recommendation` | `TEXT` | | Suggested actions for tactical response |
| `analysis` | `TEXT` | | Consolidated analysis text |
| `recommended_resources` | `TEXT`| | JSON list of recommended asset types |
| `resource_summary` | `TEXT` | | Text summary of required equipment |
| `image_analysis` | `TEXT` | | Computer vision metadata from uploaded photo |
| `visual_adjustment` | `INTEGER` | `DEFAULT 0` | Score points added from image features |
| `created_at` | `TEXT` | `NOT NULL` | ISO-8601 creation timestamp |
| `coordinates_available` | `INTEGER` | `DEFAULT 1` | Flag: 1 if GPS valid, 0 if estimated |
| `ai_analysis` | `TEXT` | | Complete AI analysis payload |
| `status` | `TEXT` | `DEFAULT 'pending'` | `pending`, `under_review`, `verified`, `resolved` |
| `tracking_token` | `TEXT` | `UNIQUE` | 8-character public citizen tracking key |
| `cluster_id` | `INTEGER` | `REFERENCES clusters(id)` | Spatial cluster group ID |
| `cluster_status` | `TEXT` | `DEFAULT 'unassigned'` | Cluster assignment state |
| `cluster_match_confidence` | `REAL` | `DEFAULT 0.0` | Spatial clustering affinity score |
| `idempotency_key` | `TEXT` | `UNIQUE` | Client-generated UUID preventing duplicate submissions |
| `is_sos` | `INTEGER` | `DEFAULT 0` | 1 if triggered from SOS emergency panic button |
| `report_type` | `TEXT` | `DEFAULT 'citizen'` | `citizen`, `operator`, `sensor` |

---

### 2.2 Table: `incident_reviews` (Dynamic Review Records)
Maintains human-in-the-loop coordinator triage reviews and decisions.

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Review record identifier |
| `incident_id` | `INTEGER` | `REFERENCES incidents(id)` | Foreign key to incident |
| `incident_location` | `TEXT` | | Cached location string |
| `disaster` | `TEXT` | | Disaster type |
| `severity` | `TEXT` | | Coordinator-verified severity rating |
| `crisis_score` | `INTEGER` | | Coordinator-adjusted crisis score |
| `ai_recommendations`| `TEXT` | | Original AI recommendation draft |
| `ai_analysis` | `TEXT` | | Original AI triage reasoning |
| `reviewer_id` | `TEXT` | | Identifier of reviewing coordinator |
| `reviewer_role` | `TEXT` | | Role of reviewer (`coordinator`, `admin`) |
| `status` | `TEXT` | `DEFAULT 'pending_review'` | `pending_review`, `under_review`, `verified`, etc. |
| `reviewer_comments` | `TEXT` | | Mandatory coordinator assessment notes |
| `created_at` | `TEXT` | | Timestamp review was initiated |
| `updated_at` | `TEXT` | | Timestamp review was finalized |

---

### 2.3 Table: `coordination_activity_logs` (Dynamic Audit Trail Records)
Append-only immutable audit trail recording every state transition and human review action.

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Audit log record ID |
| `incident_id` | `INTEGER` | `REFERENCES incidents(id)` | Target incident ID |
| `review_id` | `INTEGER` | `REFERENCES incident_reviews(id)`| Related review ID |
| `assignment_id` | `INTEGER` | | Related simulated assignment ID |
| `actor` | `TEXT` | `NOT NULL` | Username of coordinator who executed action |
| `actor_role` | `TEXT` | `NOT NULL` | Role of actor |
| `action` | `TEXT` | `NOT NULL` | Action taken: `status_change`, `comment_added`, etc. |
| `previous_status` | `TEXT` | | Previous state machine status |
| `new_status` | `TEXT` | | Resulting state machine status |
| `comment` | `TEXT` | | Coordinator's justification comment |
| `created_at` | `TEXT` | `NOT NULL` | ISO-8601 audit timestamp |

---

### 2.4 Table: `resources` (Demonstration Inventory Records)
Physical emergency equipment registered in the municipal jurisdiction.

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `TEXT` | `PRIMARY KEY` | Equipment code (e.g., `AMB-01`, `BOAT-04`) |
| `name` | `TEXT` | `NOT NULL` | Asset title |
| `type` | `TEXT` | `NOT NULL` | Ambulance, Rescue Boat, Fire Truck, Generator |
| `latitude` | `REAL` | `NOT NULL` | Depot / base latitude |
| `longitude` | `REAL` | `NOT NULL` | Depot / base longitude |
| `status` | `TEXT` | `DEFAULT 'available'` | `available`, `dispatched`, `maintenance` |
| `capacity` | `INTEGER` | `DEFAULT 1` | Crew or passenger capacity |

---

### 2.5 Table: `simulated_assignments` (Dynamic Simulation Records)
Coordinator-staged asset allocations explicitly tagged with `is_simulation = 1` to maintain strict safety isolation from live operational dispatch systems.

| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Assignment ID |
| `incident_id` | `INTEGER` | `REFERENCES incidents(id)` | Incident target |
| `review_id` | `INTEGER` | `REFERENCES incident_reviews(id)`| Coordination review ID |
| `resource_id` | `TEXT` | `REFERENCES resources(id)` | Allocated equipment code |
| `volunteer_id` | `INTEGER` | `REFERENCES volunteers(id)` | Allocated volunteer ID |
| `category` | `TEXT` | | Equipment or volunteer category |
| `status` | `TEXT` | `NOT NULL DEFAULT 'Proposed'` | Lifecycle state: `Proposed`, `Approved`, `Assigned`, `In Progress`, `Completed`, `Cancelled` |
| `assigned_by` | `TEXT` | | Coordinator username |
| `assigned_by_role` | `TEXT` | | Role of coordinator (`coordinator`, `admin`) |
| `is_simulation` | `INTEGER` | `NOT NULL DEFAULT 1` | Safety isolation flag: strictly 1 for all simulated assignments |
| `notes` | `TEXT` | | Tactical coordinator instructions |
| `assignment_timestamp` | `TEXT`| | Scheduled dispatch timestamp |
| `created_at` | `TEXT` | | Creation timestamp |
| `updated_at` | `TEXT` | | Last update timestamp |

---

### 2.6 Table: `volunteers` & `volunteer_skills` (Demonstration Responder Roster)
Manages the civilian responder roster and verified competencies.

- **`volunteers` Columns:** `id` (PK), `user_id`, `display_name`, `email`, `phone`, `service_area`, `latitude`, `longitude`, `status` (`active`, `pending`, `suspended`), `availability` (`available`, `busy`, `offline`), `availability_updated_at`, `certifications`, `notes`, `created_at`, `updated_at`.
- **`volunteer_skills` Columns:** `id` (PK), `volunteer_id` (FK $\rightarrow$ `volunteers.id`), `skill_name` (`First Aid`, `Search & Rescue`, `Boat Operator`, `Paramedic`, `Communications`).

---

### 2.7 Other System Tables
- **`clusters`:** Stores spatial incident cluster boundaries generated during clustering runs.
- **`cluster_reviews`:** Coordinator reviews of clustered events.
- **`review_comments`:** Discussion threads on incident reviews.
- **`volunteer_assignments`:** Volunteer task allocations.
- **`volunteer_approval_logs`:** Audit records of administrator volunteer approvals.
- **`volunteer_assignment_logs`:** State transition logs for volunteer tasks.
- **`digital_twin_scenarios`:** Saved simplified 2D cellular automata simulation scenarios.
- **`users`:** Authenticated coordinator and administrator credentials.
- **`sqlite_sequence`:** Internal SQLite autoincrement sequence counters.

---

## 3. Database Indices (20 Optimized Indices)

| Index Name | Table Target | Indexed Column(s) | Architectural Optimization Rationale |
| :--- | :--- | :--- | :--- |
| `idx_incidents_idempotency` | `incidents` | `idempotency_key` | Sub-millisecond lookup during offline sync deduplication |
| `idx_incidents_idempotency_key` | `incidents` | `idempotency_key` | Enforces unique constraint integrity |
| `idx_incidents_tracking_token` | `incidents` | `tracking_token` | Instant public citizen status tracking queries |
| `idx_incidents_status` | `incidents` | `status` | Accelerates coordinator queue filtering by state |
| `idx_incidents_created_at` | `incidents` | `created_at` | Fast chronological ordering of incident feeds |
| `idx_incidents_disaster_severity` | `incidents` | `disaster, severity`| Composite index for analytical multi-hazard queries |
| `idx_incident_reviews_status` | `incident_reviews` | `status` | Speeds up review queue rendering in Coordination Center |
| `idx_incident_reviews_incident_id` | `incident_reviews` | `incident_id` | Fast join between reviews and primary incident records |
| `idx_coord_activity_incident` | `coordination_activity_logs` | `incident_id` | Audit trail extraction per incident |
| `idx_coord_activity_action` | `coordination_activity_logs` | `action` | Rapid analytical filtering of coordinator actions |
| `idx_simulated_assignments_incident`| `simulated_assignments`| `incident_id` | Links staged equipment to specific disaster sites |
| `idx_simulated_assignments_status` | `simulated_assignments` | `status` | Filters simulation scenarios by lifecycle status |
| `idx_review_comments_review_id` | `review_comments` | `review_id` | Thread rendering for coordinator discussions |

---

## 4. Database Backup, Recovery & Retention Engineering

### 4.1 Zero-Downtime Backup Engine (`backend/scripts/backup_db.py`)
- **Mechanism:** Invokes SQLite's native C-level `src_conn.backup(dest_conn, pages=100)`.
- **Lock-Free Operation:** Acquires a transient read lock on 100-page increments, allowing concurrent HTTP requests to read and write without blocking.
- **Integrity Validation:** Runs `PRAGMA integrity_check` on the completed destination file and writes a companion `.sha256` checksum sidecar.
- **Automated Retention:** Automatically purges backup archives older than 7 days (configurable via `--retention-days`).

### 4.2 Safe Restoration Engine (`backend/scripts/restore_db.py`)
- **Dry-Run Inspection (`--verify-only`):** Mounts candidate backup file inside an isolated temporary directory, computes SHA-256 hash, counts tables, and confirms index consistency without touching the active production database.
- **Guarded Execution:** Overwriting the active database requires the explicit `--force` flag.

---
*Verified against CrisisMind 3.0 codebase, November 2026.*

