# CrisisMind — Project Blueprint

> [!WARNING]
> ### Historical Conceptual Blueprint — Not the Current Operational Specification
> **This document is a historical record of the initial hackathon concept and aspirational design (August 2026).**
> - Some early ideas in this blueprint—such as automatic dispatch, live shelter occupancy feeds, and fixed rescue arrival ETAs—were exploratory brainstorming concepts.
> - The implemented platform, **CrisisMind 3.0**, strictly enforces **human-in-the-loop governance** where all AI assessments are advisory and all resource allocations are **simulated**. CrisisMind 3.0 never executes autonomous real-world dispatches.
> - References to shelters, routes, and ETAs in this document are hypothetical demonstration examples, NOT verified live emergency feeds or guaranteed rescue instructions.
> - For the accurate, implemented technical specification and safety boundaries, refer to [README.md](README.md) and [CRISISMIND_3_0_FINAL_PROJECT_REPORT.md](CRISISMIND_3_0_FINAL_PROJECT_REPORT.md).

> **The complete technical specification for building CrisisMind from scratch (Historical Hackathon Design).**  
> **Date:** 2026-08-23 | **Target:** Academic hackathon decision-support concept

---

## 1. Vision & Elevator Pitch

### What Is CrisisMind?

**CrisisMind** is an AI-powered, crowdsourced disaster intelligence platform that enables citizens to report emergencies in real-time with geo-tagged photos and auto-detected GPS location, while giving authorities a live command center with AI triage, resource dispatch, volunteer coordination, and real-time situational awareness — all updated instantly via WebSockets.

### 30-Second Pitch

> "Every year, disasters affect 350 million people worldwide, and the #1 problem isn't the disaster itself — it's the chaos of coordinating response. CrisisMind gives citizens a one-tap way to report emergencies, and gives authorities an AI-powered command center that triages every report, dispatches resources, and coordinates volunteers — all in real-time. It's the bridge between someone screaming for help and the team that can save them."

### Core Design Principles

| Principle | Why |
|---|---|
| **Real data, not demo data** | Real geocoding, real weather, real-time feeds. No hardcoded resources. |
| **Multi-disaster from day one** | Floods, earthquakes, fires, cyclones, landslides, industrial accidents |
| **Citizen + Authority dual interface** | Two distinct experiences: public reporter vs. admin command center |
| **AI as co-pilot, not gimmick** | Gemini does real work: triaging reports, assessing damage, generating briefings |
| **Real-time or nothing** | WebSocket-powered live updates. No page refreshes. |
| **Mobile-first** | Most disaster victims have phones, not laptops |
| **Every crisis matters** | Triage prioritizes response order, not human worth |

---

## 2. The Triage System (Not "Crisis Scoring")

### Why Not Scores?

A crisis is a crisis. Rating someone's emergency as "23/100" is dehumanizing and operationally misleading. Real disaster systems (NDMA, FEMA, hospital ERs) use **triage** — a system that decides **who gets help first** when resources are limited, without implying that anyone's crisis "doesn't matter."

### The Four Triage Levels

| Level | Icon | Color | Meaning | System Action |
|---|---|---|---|---|
| 🔴 **IMMEDIATE** | `⬤` | `#DC2626` | Active life threat. People trapped, injured, drowning. | Propose simulated allocation for immediate coordinator review. Push alert to responders. |
| 🟠 **URGENT** | `▲` | `#EA580C` | Escalating danger. Evacuation needed. Infrastructure failing. | Queue for dispatch within 30 min. Alert area responders. |
| 🟡 **DELAYED** | `◆` | `#CA8A04` | Damage present but no immediate life threat. Property at risk. | Add to response queue. Monitor for escalation. |
| 🟢 **MONITOR** | `●` | `#16A34A` | Potential threat developing. Early warning. Situation stable. | Watch list. Prepare resources. No immediate dispatch. |

### How Triage Is Calculated (Under the Hood)

The system uses a **weighted multi-factor algorithm** internally to assign triage levels. Users never see a raw number — they see the triage level and a human-readable reason.

**Input Factors:**

| Factor | Weight | Source |
|---|---|---|
| Life threat indicators | 30% | AI analysis of report text ("trapped," "injured," "drowning") |
| People affected | 25% | Reported count or AI estimate from text/image |
| Damage severity | 20% | AI vision analysis of uploaded photos |
| Escalation risk | 15% | Weather data, disaster type, time of day |
| Access difficulty | 10% | Road status, terrain, distance from resources |

**Triage Assignment:**

```
internal_score = weighted_sum(factors)

if internal_score >= 75 → IMMEDIATE
if internal_score >= 50 → URGENT
if internal_score >= 25 → DELAYED
else                    → MONITOR
```

**What the user sees (example):**

> 🔴 **IMMEDIATE** — 12 people reported trapped in flooded building. Water rising. Elderly residents present. Rescue Boat RB-02 proposed (Hypothetical demonstration example: estimated transit indicator 8 min — not a real-world dispatch or guaranteed arrival).

NOT: "Crisis Score: 87/100"

### Escalation Rules

- Any report mentioning "trapped," "drowning," "collapsed," "fire spreading" → auto-escalate to **IMMEDIATE**
- If 3+ reports cluster within 500m in 15 minutes → auto-escalate entire zone to **URGENT**
- Weather alert (Red Warning) in area → auto-escalate all MONITOR incidents to **DELAYED**
- No response after 30 minutes on URGENT → auto-escalate to **IMMEDIATE**

---

## 3. Feature Breakdown

### Module 1: Public Portal (Citizen-Facing)

| # | Feature | Description | Priority |
|---|---|---|---|
| 1 | **One-Tap Emergency Report** | Submit: auto GPS location, description, photo, disaster category | 🔴 Must |
| 2 | **SOS Panic Button** | One-tap emergency. Auto-captures location. Sends instant alert to command center. | 🔴 Must |
| 3 | **Live Crisis Map** | See all active incidents near you, color-coded by triage level, with clustering | 🔴 Must |
| 4 | **Safety Alerts Feed** | Real-time push notifications for disasters in your area | 🟠 Should |
| 5 | **Nearby Shelters & Resources** | Map overlay showing demonstration reference locations for shelters and relief points (illustrative reference only) | 🟠 Should |
| 6 | **Report Upvoting** | Citizens can confirm/upvote existing reports (crowdsource verification) | 🟡 Nice |
| 7 | **Offline Report Queue** | Submit reports without internet — auto-syncs when connectivity returns | 🟡 Nice |
| 8 | **Multi-language Support** | Hindi + English (expandable) | 🟡 Nice |

### Module 2: Command Center (Authority Dashboard)

| # | Feature | Description | Priority |
|---|---|---|---|
| 9 | **Real-Time Incident Feed** | Live-updating stream of incoming reports via WebSocket | 🔴 Must |
| 10 | **AI Triage Engine** | Auto-classify incoming reports: disaster type, triage level, urgency reasoning | 🔴 Must |
| 11 | **Incident Detail View** | Full details: photos, AI analysis, timeline, assigned resources, location on map | 🔴 Must |
| 12 | **Resource Manager** | Track resources (ambulances, shelters, teams). Dispatch to incidents. | 🔴 Must |
| 13 | **Crisis Heatmap** | Density visualization showing incident clusters / hot zones | 🟠 Should |
| 14 | **Report Verification** | Mark reports as verified / duplicate / false alarm. AI suggests duplicates. | 🟠 Should |
| 15 | **AI Situation Summary** | Gemini generates a narrative briefing from all active incidents in an area | 🟠 Should |
| 16 | **Volunteer Coordination** | Volunteers register with skills + location. Assign tasks. Track status. | 🟡 Nice |
| 17 | **Analytics Dashboard** | Charts: incidents/hour, response times, triage distribution, resource utilization | 🟡 Nice |
| 18 | **Incident Timeline** | Full audit trail: who reported, when triaged, when resources dispatched, when resolved | 🟡 Nice |

### Module 3: AI Intelligence Layer

| # | Feature | Description | Priority |
|---|---|---|---|
| 19 | **Multi-Disaster NLP Triage** | Gemini classifies any emergency text → type + triage + entities + actions | 🔴 Must |
| 20 | **Image Damage Assessment** | Gemini Vision analyzes photos → damage level, people visible, road status | 🔴 Must |
| 21 | **Duplicate Detection** | Flag reports from same location + time window as potential duplicates | 🟠 Should |
| 22 | **Auto-Summarization** | Generate situation reports from clustered incidents in a geographic zone | 🟡 Nice |

### Module 4: Geospatial Engine

| # | Feature | Description | Priority |
|---|---|---|---|
| 23 | **Multi-Layer Interactive Map** | Incidents + resources + shelters + heatmaps on one map | 🔴 Must |
| 24 | **Marker Clustering** | Auto-cluster nearby incidents at low zoom, expand at high zoom | 🔴 Must |
| 25 | **Resource Radius Overlay** | Show coverage/reach radius for each resource | 🟡 Nice |
| 26 | **Geofence Alerts** | Alert when incidents cluster in a defined zone | 🟡 Nice |

---

## 4. Tech Stack

```
┌──────────────────────────────────────────────────────────┐
│                      FRONTEND                            │
│                                                          │
│  React 19 + Vite 8                                       │
│  React Router v7 (page routing)                          │
│  Leaflet + React-Leaflet (maps — free, no token needed)  │
│    OR Mapbox GL JS (if you get a free Mapbox token)      │
│  Socket.IO Client (real-time updates)                    │
│  Recharts (analytics charts)                             │
│  Firebase SDK (Auth + Firestore + Storage + Messaging)   │
│  PWA: Service Worker + IndexedDB (offline queue)         │
├──────────────────────────────────────────────────────────┤
│                      BACKEND                             │
│                                                          │
│  Python 3.12+                                            │
│  FastAPI (HTTP API framework)                            │
│  python-socketio (WebSocket server)                      │
│  uvicorn (ASGI server)                                   │
│  Firebase Admin SDK (token verification + Firestore)     │
│  google-genai (Gemini API client)                        │
│  geopy (geocoding)                                       │
│  Pillow (image validation)                               │
│  python-dotenv (env management)                          │
│  httpx (async HTTP for external APIs)                    │
├──────────────────────────────────────────────────────────┤
│                    AI / ML LAYER                         │
│                                                          │
│  Google Gemini 2.5 Flash                                 │
│    - Text analysis (structured JSON output)              │
│    - Vision analysis (image → damage assessment)         │
│    - Embeddings (duplicate detection) [stretch]          │
├──────────────────────────────────────────────────────────┤
│                  EXTERNAL SERVICES                       │
│                                                          │
│  Firebase Authentication (Google + Phone sign-in)        │
│  Firebase Firestore (primary database)                   │
│  Firebase Storage (image uploads)                        │
│  Firebase Cloud Messaging (push notifications)           │
│  OpenWeatherMap API (live weather + alerts)               │
│  Nominatim (free geocoding — address → coordinates)      │
├──────────────────────────────────────────────────────────┤
│                    DEPLOYMENT                            │
│                                                          │
│  Frontend → Vercel (free) or Firebase Hosting             │
│  Backend  → Railway (free tier) or Render                │
│  Database → Firebase Firestore (free tier: 1GB + 50K     │
│             reads/day + 20K writes/day)                  │
└──────────────────────────────────────────────────────────┘
```

### Why Firestore Over PostgreSQL?

| Factor | Firestore | PostgreSQL |
|---|---|---|
| Setup time | 5 minutes | 30+ minutes (schema, migrations, hosting) |
| Real-time listeners | Built-in (onSnapshot) | Need to build with triggers/WebSockets |
| Free tier | Generous (50K reads/day) | Need Supabase or self-host |
| Geo queries | Basic (geohash workaround) | Excellent (PostGIS) |
| Relations/JOINs | Poor (denormalized) | Excellent |
| **Verdict** | **Use for hackathon** | Use if you productionize later |

The backend uses a repository pattern so the database layer can be swapped to PostgreSQL + PostGIS after the hackathon without rewriting business logic.

---

## 5. User Roles & Authentication

| Role | How They Sign Up | What They Can Do |
|---|---|---|
| **Citizen** | Google sign-in or phone number | Submit reports, view map, receive alerts, upvote reports |
| **Volunteer** | Sign up + fill volunteer profile (skills, location) | Everything citizen can do + accept task assignments, update status |
| **Responder** | Invited by admin (admin sets custom claim) | Everything + view command center, dispatch resources, verify reports |
| **Admin** | First user or manually set via Firebase console | Full access: manage users, resources, system config |

**Auth Flow:**

```
User clicks "Sign In" → Firebase Auth (Google/Phone)
                       → Returns Firebase ID Token
                       → Frontend sends token in Authorization header
                       → Backend verifies with Firebase Admin SDK
                       → Extracts role from custom claims
                       → Grants/denies access
```

---

## 6. Page / Route Architecture

```
/                          → Landing page (hero + live stats + CTA)
/login                     → Sign in (Google / Phone)
/report                    → Emergency report form (citizen)
/sos                       → SOS panic button (full-screen, one tap)
/map                       → Full-screen live crisis map (public)
/alerts                    → Safety alerts feed
/shelters                  → Demonstration shelter & resource directory (reference locations only)
/profile                   → User profile + notification preferences

/dashboard                 → Command center (responder/admin only)
  /dashboard/feed          → Live incident feed + AI triage
  /dashboard/incident/:id  → Incident detail + timeline
  /dashboard/resources     → Resource manager + map
  /dashboard/volunteers    → Volunteer coordination
  /dashboard/analytics     → Charts & summary reports
  /dashboard/settings      → System configuration
```

---

## 7. Data Models

### Incident

```javascript
{
  id: "auto-generated",
  type: "flood" | "earthquake" | "fire" | "cyclone" | "landslide" | "industrial" | "medical" | "other",
  title: "Building collapsed in Sector 5",       // AI-generated or user-provided
  description: "3-story building collapsed...",   // User-provided text
  location: { lat: 18.5204, lng: 73.8567 },      // GeoPoint
  address: "Sector 5, Pune, Maharashtra",         // Reverse geocoded or user-typed
  
  // Triage (replaces crisis scoring)
  triage_level: "IMMEDIATE" | "URGENT" | "DELAYED" | "MONITOR",
  triage_reason: "12 people trapped. Water rising. Elderly present.",
  triage_internal_score: 87,                      // Hidden from UI, used for sorting
  
  status: "reported" | "verified" | "responding" | "resolved" | "false_alarm",
  
  // Who reported
  reported_by: { uid: "...", name: "...", phone: "..." },
  
  // Media
  images: ["gs://bucket/incident-abc/photo1.jpg"],  // Firebase Storage URLs
  
  // AI Analysis
  ai_analysis: {
    disaster_type: "Flood",
    severity: "Critical",
    people_at_risk: 12,
    life_threat: true,
    urgency: "Immediate",
    damage_level: "High",
    recommended_actions: ["Deploy rescue boat", "Evacuate building", "Alert medical team"],
    confidence: 85,
    reasoning: ["Multiple people reported trapped", "Water level rising", "Elderly residents mentioned"]
  },
  
  // Vision analysis (if image uploaded)
  vision_analysis: {
    damage_level: "High",
    flood_probability: 90,
    people_visible: 5,
    road_blocked: true,
    buildings_affected: 2,
    confidence: 78,
    reasoning: ["Significant flooding visible", "Road submerged", "People on rooftop"]
  } | null,
  
  // Context
  weather: {
    temperature: 29,
    humidity: 84,
    wind_speed: 18,
    rainfall: 42,
    condition: "Heavy Rain",
    alert: "Orange Warning"
  },
  
  // Crowdsource
  upvotes: 7,
  upvoted_by: ["uid1", "uid2"],
  verification: "unverified" | "verified" | "duplicate" | "false",
  verified_by: { uid: "...", name: "..." } | null,
  duplicate_of: "incident-id" | null,
  
  // Response
  assigned_resources: ["resource-id-1", "resource-id-2"],
  assigned_volunteers: ["volunteer-uid-1"],
  
  // Timestamps
  created_at: Timestamp,
  updated_at: Timestamp,
  resolved_at: Timestamp | null
}
```

### Resource

```javascript
{
  id: "AMB-001",
  name: "City Ambulance Unit 1",
  type: "ambulance" | "fire_brigade" | "rescue_boat" | "shelter" | "medical_team" | "rescue_team" | "supply_vehicle",
  location: { lat: 18.5310, lng: 73.8750 },
  status: "available" | "dispatched" | "en_route" | "on_scene" | "offline",
  capacity: 4,
  current_assignment: "incident-id" | null,
  contact_phone: "+91-XXXXXXXXXX",
  contact_name: "Dr. Sharma",
  coverage_radius_km: 15,
  created_at: Timestamp,
  updated_at: Timestamp
}
```

### User

```javascript
{
  uid: "firebase-auth-uid",
  name: "Pranav Badgujar",
  email: "pranav@example.com",
  phone: "+91-XXXXXXXXXX",
  role: "citizen" | "volunteer" | "responder" | "admin",
  avatar_url: "https://...",
  location: { lat: 18.52, lng: 73.85 } | null,    // Last known, for nearby alerts
  
  // Volunteer-specific
  skills: ["first_aid", "driving", "swimming", "medical"],
  availability: "available" | "busy" | "offline",
  
  // Preferences
  notification_prefs: { push: true, sms: false, email: true },
  language: "en" | "hi",
  
  created_at: Timestamp,
  last_active: Timestamp
}
```

### Alert

```javascript
{
  id: "auto-generated",
  type: "incident" | "weather" | "system" | "sos",
  severity: "info" | "warning" | "critical",
  title: "Flood Warning — Sector 5",
  message: "Heavy flooding reported. Avoid the area. Nearest shelter: Community Hall (illustrative demonstration reference point only)",
  target_location: { lat: 18.52, lng: 73.85 } | null,
  target_radius_km: 5 | null,
  incident_ref: "incident-id" | null,
  channels: ["push", "in_app"],
  created_at: Timestamp,
  read_by: ["uid1", "uid2"]
}
```

### TimelineEvent (sub-collection of Incident)

```javascript
{
  id: "auto-generated",
  type: "reported" | "triaged" | "verified" | "resource_dispatched" | "volunteer_assigned" | "status_changed" | "escalated" | "resolved",
  description: "Rescue Boat RB-02 simulated assignment (Demonstration ETA example: 8 min — unverified estimate)",
  actor: { uid: "...", name: "...", role: "responder" },
  metadata: { resource_id: "RB-02", eta_minutes: 8, note: "Demonstration estimate only" },
  timestamp: Timestamp
}
```

---

## 8. AI Prompt Engineering

### 8.1 Multi-Disaster Triage Prompt (Gemini Text)

```python
TRIAGE_PROMPT = """You are an emergency triage analyst for a disaster management system.
Analyze the following emergency report and return a structured JSON assessment.

Rules:
- disaster_type must be one of: Flood, Earthquake, Fire, Cyclone, Landslide, Industrial, Medical, Other
- severity must be one of: Low, Moderate, High, Critical
- urgency must be one of: Low, Moderate, High, Immediate
- life_threat is true if anyone is trapped, drowning, injured, burning, or in active danger
- people_at_risk should be a number. If not stated, estimate from context. Use 0 if unknown.
- confidence must be 0-100
- recommended_actions should be 2-5 specific, operational instructions
- reasoning should explain WHY you assessed each factor the way you did

Location: {location}
Report: {description}
Current weather: {weather_summary}
Time of day: {time_of_day}
"""

TRIAGE_SCHEMA = {
    "type": "object",
    "properties": {
        "disaster_type": {"type": "string"},
        "severity": {"type": "string"},
        "people_at_risk": {"type": "integer"},
        "life_threat": {"type": "boolean"},
        "urgency": {"type": "string"},
        "recommended_actions": {"type": "array", "items": {"type": "string"}},
        "reasoning": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number"},
        "estimated_response_time": {"type": "string"},
        "evacuation_needed": {"type": "boolean"},
        "vulnerable_groups": {"type": "array", "items": {"type": "string"}}
    },
    "required": [
        "disaster_type", "severity", "people_at_risk", "life_threat",
        "urgency", "recommended_actions", "reasoning", "confidence",
        "estimated_response_time", "evacuation_needed", "vulnerable_groups"
    ]
}
```

### 8.2 Vision Analysis Prompt (Gemini Vision)

```python
VISION_PROMPT = """You are a disaster damage assessment analyst. Examine this image for
emergency-response signals only.

Rules:
- damage_level: Low, Moderate, High, Critical
- flood_probability: 0-100 (how likely is flooding visible)
- Count only VISIBLY discernible people, vehicles, buildings
- Do NOT identify individuals or infer personal attributes
- road_blocked: true only if road is clearly impassable
- If something cannot be determined, use 0 or "Not assessed"
- visual_severity: Low, Moderate, High, Critical
- confidence: 0-100

Be conservative. Better to underestimate than overestimate."""

VISION_SCHEMA = {
    "type": "object",
    "properties": {
        "damage_level": {"type": "string"},
        "flood_probability": {"type": "number"},
        "people_visible": {"type": "integer"},
        "vehicles_visible": {"type": "integer"},
        "road_blocked": {"type": "boolean"},
        "buildings_affected": {"type": "integer"},
        "visual_severity": {"type": "string"},
        "confidence": {"type": "number"},
        "reasoning": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["damage_level", "flood_probability", "people_visible",
                  "vehicles_visible", "road_blocked", "buildings_affected",
                  "visual_severity", "confidence", "reasoning"]
}
```

### 8.3 Situation Summary Prompt (Gemini — for admin briefings)

```python
SUMMARY_PROMPT = """You are a disaster situation analyst. Generate a concise operational
briefing from the following active incidents in {area_name}.

Format the response as a 3-paragraph briefing:
1. SITUATION: What is happening, how many incidents, what types, affected area
2. RESPONSE: What resources are deployed, what gaps exist
3. OUTLOOK: Is the situation escalating or stabilizing, what to prepare for

Active incidents:
{incidents_json}

Current weather: {weather}
Time: {current_time}
"""
```

---

## 9. Real-Time Architecture

### WebSocket Event Flow

```
  Citizen                  Server                   AI                  Command Center         Firebase Push
    │                        │                       │                        │                      │
    │── POST /api/incidents ─▶│                       │                        │                      │
    │                        │── Save to Firestore ──▶│                        │                      │
    │                        │── WS: incident:new ────────────────────────────▶│                      │
    │◀── HTTP 201 ───────────│                       │                        │                      │
    │                        │── Analyze (async) ────▶│                        │                      │
    │                        │◀── Triage JSON ───────│                        │                      │
    │                        │── Calculate triage ───▶│                        │                      │
    │                        │── Update Firestore ───▶│                        │                      │
    │                        │── WS: incident:triaged ───────────────────────▶│                      │
    │                        │                       │                        │                      │
    │                   [If IMMEDIATE]                │                        │                      │
    │                        │── Push notification ──────────────────────────────────────────────────▶│
    │                        │── WS: alert:critical ─────────────────────────▶│                      │
    │                        │── Propose allocation ─▶│ (Historical concept)   │                      │
    │                        │── WS: resource:staged ────────────────────────▶│ (Requires human sign-off)
    │                        │                       │                        │                      │
```

*(Note: The above diagram represents the early hackathon concept. Implemented CrisisMind 3.0 eliminates autonomous auto-dispatch in favor of coordinator review before simulated staging).*

### Socket.IO Rooms

| Room | Who Joins | Events Received |
|---|---|---|
| `public` | All connected users | `incident:new`, `alert:critical` |
| `dashboard` | Responders + Admins | All events |
| `incident:{id}` | Anyone viewing that incident | Updates for that specific incident |
| `geo:{geohash}` | Citizens in that geographic area | Nearby alerts + incidents |

---

## 10. API Design

### Public Endpoints (Citizen)

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/incidents` | Required | Submit new emergency report (multipart: text + image) |
| `GET` | `/api/incidents` | Optional | List active incidents (filterable by type, triage, bounds) |
| `GET` | `/api/incidents/:id` | Optional | Get incident detail |
| `POST` | `/api/incidents/:id/upvote` | Required | Upvote/confirm a report |
| `POST` | `/api/sos` | Required | Panic button — instant IMMEDIATE triage |
| `GET` | `/api/resources/nearby` | Optional | Find resources near lat/lng |
| `GET` | `/api/shelters/nearby` | Optional | Find shelters near lat/lng |
| `GET` | `/api/weather/:lat/:lng` | Optional | Get weather for coordinates |
| `GET` | `/api/alerts` | Required | Get alerts for current user's area |

### Admin Endpoints (Responder/Admin)

| Method | Path | Auth | Description |
|---|---|---|---|
| `PATCH` | `/api/incidents/:id/status` | Admin | Update status (responding/resolved/false_alarm) |
| `PATCH` | `/api/incidents/:id/verify` | Admin | Verify / mark duplicate / reject |
| `POST` | `/api/resources` | Admin | Add a new resource to the system |
| `PATCH` | `/api/resources/:id` | Admin | Update resource details |
| `POST` | `/api/resources/:id/dispatch` | Admin | Dispatch resource to an incident |
| `PATCH` | `/api/resources/:id/release` | Admin | Release resource back to available |
| `GET` | `/api/analytics/summary` | Admin | Dashboard analytics data |
| `POST` | `/api/alerts/broadcast` | Admin | Send mass alert to area |
| `GET` | `/api/volunteers` | Admin | List registered volunteers |
| `POST` | `/api/volunteers/:uid/assign` | Admin | Assign volunteer to incident/task |
| `GET` | `/api/ai/summary/:area` | Admin | Generate AI situation briefing |

### WebSocket Events

| Event | Direction | Payload |
|---|---|---|
| `incident:new` | Server → `public` + `dashboard` | `{ id, type, address, triage_level, location }` |
| `incident:triaged` | Server → `dashboard` | `{ id, triage_level, triage_reason, ai_analysis }` |
| `incident:verified` | Server → `dashboard` | `{ id, verification, verified_by }` |
| `incident:status_changed` | Server → All | `{ id, old_status, new_status }` |
| `resource:dispatched` | Server → `dashboard` | `{ resource_id, incident_id, eta }` |
| `resource:status_changed` | Server → `dashboard` | `{ resource_id, old_status, new_status }` |
| `alert:critical` | Server → `public` | `{ alert_id, title, message, location }` |
| `sos:received` | Server → `dashboard` | `{ uid, name, location, timestamp }` |
| `help_en_route` | Server → Reporter | `{ incident_id, resource_type, eta }` |

---

## 11. Project Directory Structure

```
CrisisMind/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                    # FastAPI app + Socket.IO mount
│   │   ├── config.py                  # Settings from environment
│   │   ├── dependencies.py            # Firebase auth verification dependency
│   │   │
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── incidents.py           # Report submission + CRUD
│   │   │   ├── resources.py           # Resource management
│   │   │   ├── auth.py                # Login verification + role check
│   │   │   ├── alerts.py              # Alert management + broadcast
│   │   │   ├── volunteers.py          # Volunteer coordination
│   │   │   ├── analytics.py           # Dashboard data
│   │   │   └── sos.py                 # Panic button endpoint
│   │   │
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── ai_triage.py           # Gemini multi-disaster triage
│   │   │   ├── ai_vision.py           # Gemini Vision damage assessment
│   │   │   ├── ai_summarizer.py       # AI situation briefing generator
│   │   │   ├── triage_calculator.py   # Multi-factor triage scoring engine
│   │   │   ├── weather.py             # OpenWeatherMap integration
│   │   │   ├── geocoder.py            # Nominatim geocoding
│   │   │   ├── notification.py        # Firebase Cloud Messaging
│   │   │   └── resource_dispatch.py   # Smart resource assignment
│   │   │
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── incident.py            # Pydantic request/response models
│   │   │   ├── resource.py
│   │   │   ├── user.py
│   │   │   └── alert.py
│   │   │
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   └── firestore.py           # Firestore CRUD operations
│   │   │
│   │   └── realtime/
│   │       ├── __init__.py
│   │       └── socket_handlers.py     # Socket.IO event handlers
│   │
│   ├── requirements.txt
│   ├── .env.example
│   └── Dockerfile                     # Optional: for deployment
│
├── frontend/
│   ├── public/
│   │   ├── manifest.json              # PWA manifest
│   │   ├── sw.js                      # Service worker (offline queue)
│   │   ├── favicon.svg
│   │   └── icons/                     # PWA icons (192x192, 512x512)
│   │
│   ├── src/
│   │   ├── main.jsx                   # React entry point
│   │   ├── App.jsx                    # React Router shell
│   │   ├── firebase.js                # Firebase init (Auth + Firestore + Storage + Messaging)
│   │   ├── socket.js                  # Socket.IO client singleton
│   │   │
│   │   ├── pages/
│   │   │   ├── Landing.jsx            # Hero + live stats + CTA
│   │   │   ├── Login.jsx              # Firebase Auth UI
│   │   │   ├── ReportForm.jsx         # Emergency report (citizen)
│   │   │   ├── SOSPage.jsx            # Full-screen panic button
│   │   │   ├── CrisisMap.jsx          # Full-screen public map
│   │   │   ├── Alerts.jsx             # Safety alerts feed
│   │   │   ├── Shelters.jsx           # Nearby resource finder
│   │   │   ├── Profile.jsx            # User profile + settings
│   │   │   └── dashboard/
│   │   │       ├── DashboardLayout.jsx # Sidebar + content area
│   │   │       ├── IncidentFeed.jsx    # Live incident stream
│   │   │       ├── IncidentDetail.jsx  # Single incident view
│   │   │       ├── ResourceManager.jsx # Resource CRUD + map
│   │   │       ├── Volunteers.jsx      # Volunteer management
│   │   │       ├── Analytics.jsx       # Charts + metrics
│   │   │       └── Settings.jsx        # System config
│   │   │
│   │   ├── components/
│   │   │   ├── Navbar.jsx
│   │   │   ├── ProtectedRoute.jsx     # Auth guard component
│   │   │   ├── SOSButton.jsx          # Floating SOS button (appears on all pages)
│   │   │   ├── IncidentCard.jsx       # Incident list item
│   │   │   ├── TriageBadge.jsx        # Color-coded triage level display
│   │   │   ├── MapLayers.jsx          # Map layer toggle controls
│   │   │   ├── HeatmapOverlay.jsx     # Heatmap layer for map
│   │   │   ├── ResourceMarker.jsx     # Resource icon on map
│   │   │   ├── AIAnalysisPanel.jsx    # AI analysis display card
│   │   │   ├── WeatherBanner.jsx      # Weather alert bar
│   │   │   ├── TimelineView.jsx       # Incident timeline component
│   │   │   ├── ImageUpload.jsx        # Photo upload with preview
│   │   │   └── ChartWidgets.jsx       # Reusable chart components
│   │   │
│   │   ├── hooks/
│   │   │   ├── useAuth.js             # Firebase auth state hook
│   │   │   ├── useSocket.js           # Socket.IO connection hook
│   │   │   ├── useGeolocation.js      # Browser GPS hook
│   │   │   ├── useOfflineQueue.js     # IndexedDB offline report queue
│   │   │   └── useIncidents.js        # Firestore real-time incident listener
│   │   │
│   │   ├── services/
│   │   │   ├── api.js                 # HTTP client (fetch wrapper with auth)
│   │   │   ├── firestore.js           # Firestore read/write helpers
│   │   │   └── notifications.js       # FCM token management + permission
│   │   │
│   │   ├── context/
│   │   │   ├── AuthContext.jsx        # Global auth state provider
│   │   │   └── SocketContext.jsx      # Global socket state provider
│   │   │
│   │   └── styles/
│   │       ├── index.css              # Design tokens + global reset
│   │       ├── landing.css
│   │       ├── report.css
│   │       ├── map.css
│   │       ├── dashboard.css
│   │       └── components.css
│   │
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── .env.example
│
├── .gitignore
├── README.md
└── PROJECT_BLUEPRINT.md               # This file
```

---

## 12. Environment Variables Needed

### Backend (`backend/.env`)

```env
# Gemini AI
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash

# Weather
OPENWEATHER_API_KEY=your-openweather-api-key

# Firebase Admin (for token verification + server-side Firestore)
FIREBASE_SERVICE_ACCOUNT_FILE=path/to/serviceAccountKey.json
# OR
FIREBASE_SERVICE_ACCOUNT_JSON={"type":"service_account",...}

# Server
HOST=0.0.0.0
PORT=8000
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### Frontend (`frontend/.env.local`)

```env
# Firebase Web App Config (from Firebase Console > Project Settings > Your Apps)
VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_STORAGE_BUCKET=
VITE_FIREBASE_MESSAGING_SENDER_ID=
VITE_FIREBASE_APP_ID=

# Backend API
VITE_API_URL=http://localhost:8000

# Mapbox (optional — use Leaflet if you don't have a token)
VITE_MAPBOX_TOKEN=

# Firebase Cloud Messaging VAPID Key (for push notifications)
VITE_FIREBASE_VAPID_KEY=
```

### API Keys You Need to Get

| Service | Where to Get It | Cost |
|---|---|---|
| **Gemini API** | [Google AI Studio](https://aistudio.google.com/) | Free tier: generous |
| **Firebase** | [Firebase Console](https://console.firebase.google.com/) | Free (Spark plan) |
| **OpenWeatherMap** | [openweathermap.org](https://openweathermap.org/api) | Free: 1000 calls/day |
| **Mapbox** (optional) | [mapbox.com](https://www.mapbox.com/) | Free: 50K loads/month |

---

## 13. Design System

### Color Palette

```css
/* Triage Colors */
--triage-immediate:  #DC2626;   /* Red */
--triage-urgent:     #EA580C;   /* Orange */
--triage-delayed:    #CA8A04;   /* Amber */
--triage-monitor:    #16A34A;   /* Green */

/* UI Colors — Dark Theme (Command Center) */
--bg-primary:        #0A0E1A;   /* Deep navy */
--bg-secondary:      #111827;   /* Dark slate */
--bg-card:           #1E2435;   /* Card surfaces */
--bg-elevated:       #252D3F;   /* Hover/elevated */
--text-primary:      #F1F5F9;   /* Bright white */
--text-secondary:    #94A3B8;   /* Muted gray */
--text-muted:        #64748B;   /* Subtle gray */
--border:            #2A3347;   /* Subtle borders */
--accent:            #3B82F6;   /* Blue — actions/links */
--accent-glow:       #3B82F620; /* Blue glow (glassmorphism) */

/* UI Colors — Light Theme (Public Portal) */
--light-bg:          #F8FAFC;
--light-card:        #FFFFFF;
--light-text:        #0F172A;
--light-border:      #E2E8F0;

/* Status Colors */
--status-available:  #22C55E;
--status-dispatched: #F59E0B;
--status-en-route:   #3B82F6;
--status-on-scene:   #8B5CF6;
--status-offline:    #6B7280;
```

### Typography

```css
/* Use Inter from Google Fonts */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

--font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
--font-size-xs:   0.75rem;   /* 12px — labels, timestamps */
--font-size-sm:   0.875rem;  /* 14px — body small */
--font-size-base: 1rem;      /* 16px — body */
--font-size-lg:   1.125rem;  /* 18px — subheadings */
--font-size-xl:   1.25rem;   /* 20px — section titles */
--font-size-2xl:  1.5rem;    /* 24px — page titles */
--font-size-3xl:  2rem;      /* 32px — hero title */
--font-size-4xl:  2.5rem;    /* 40px — landing hero */
```

### Component Design Notes

| Component | Style |
|---|---|
| **Cards** | Glassmorphism: `backdrop-filter: blur(12px)`, semi-transparent bg, subtle border |
| **Triage badges** | Rounded pill, solid triage color, white text, subtle glow |
| **Map markers** | Custom SVG with triage color fill, pulse animation for IMMEDIATE |
| **SOS Button** | Large red circle, persistent bottom-right, pulse animation, haptic feedback |
| **Dashboard sidebar** | Dark vertical nav, icon + label, active indicator bar |
| **Incident cards** | Left-border color matches triage level, compact layout |
| **Transitions** | `transition: all 0.2s ease` on interactive elements |
| **Toasts/notifications** | Slide-in from top-right, auto-dismiss after 5s, triage-colored border |

---

## 14. Implementation Roadmap (18 Days)

### Phase 1: Scaffold & Foundation (Days 1–3)

- [ ] Create fresh project directory structure
- [ ] Initialize Vite + React project with React Router
- [ ] Set up FastAPI backend with project structure
- [ ] Create Firebase project (Auth + Firestore + Storage + FCM)
- [ ] Implement Firebase Auth (Google sign-in) on frontend
- [ ] Implement Firebase token verification on backend
- [ ] Set up Socket.IO on both client and server
- [ ] Create the design system (CSS variables, global styles)
- [ ] Build the landing page (premium hero, live stats placeholder)
- [ ] Build the Navbar with auth state

### Phase 2: Core Reporting Pipeline (Days 4–6)

- [ ] Build the emergency report form (location + GPS + description + category + image upload)
- [ ] Implement browser Geolocation API hook
- [ ] Implement image upload to Firebase Storage
- [ ] Build Gemini multi-disaster triage service (backend)
- [ ] Build Gemini Vision damage assessment service (backend)
- [ ] Build the triage calculator (multi-factor → triage level)
- [ ] Build the `/api/incidents` POST endpoint (full pipeline)
- [ ] Save incidents to Firestore with timeline events
- [ ] Wire report form → backend → Firestore → confirmation

### Phase 3: Live Map & Visualization (Days 7–9)

- [ ] Integrate Leaflet/Mapbox with multi-layer map
- [ ] Add incident markers with triage-colored icons + clustering
- [ ] Add resource markers overlay (toggle layer)
- [ ] Build the full-screen public crisis map page
- [ ] Implement Firestore real-time listener for incidents (live map updates)
- [ ] Build the nearby shelters/resources finder
- [ ] Add crisis heatmap layer

### Phase 4: Command Center (Days 10–13)

- [ ] Build dashboard layout (sidebar nav + content area)
- [ ] Build live incident feed with WebSocket updates
- [ ] Build incident detail page (AI analysis + timeline + actions)
- [ ] Build resource manager (CRUD + map placement)
- [ ] Implement resource dispatch flow (assign to incident)
- [ ] Build report verification workflow (verify/duplicate/false)
- [ ] Implement AI situation summary generator
- [ ] Build analytics page (incidents over time, triage distribution)

### Phase 5: Advanced Features (Days 14–16)

- [ ] Build SOS panic button (full-screen, one-tap)
- [ ] Implement push notifications (Firebase Cloud Messaging)
- [ ] Build volunteer registration + profile
- [ ] Implement volunteer task assignment
- [ ] Add offline report queue (Service Worker + IndexedDB)
- [ ] Add auto-escalation rules
- [ ] Build report upvoting/crowdsource verification

### Phase 6: Polish & Deploy (Days 17–18)

- [ ] Premium UI polish (micro-animations, hover effects, transitions)
- [ ] Mobile responsiveness pass (every page must work on phone)
- [ ] Performance optimization (lazy loading, code splitting)
- [ ] Deploy frontend to Vercel or Firebase Hosting
- [ ] Deploy backend to Railway or Render
- [ ] End-to-end testing of full flow
- [ ] Create hackathon demo script
- [ ] Record walkthrough video

---

## 15. Feasibility Check

### Core (Must Build)

| Feature | Difficulty | Why Feasible |
|---|---|---|
| Firebase Auth | Easy | Firebase SDK handles everything |
| Report form + GPS | Easy | Browser Geolocation API is 5 lines |
| Gemini triage | Medium | Well-documented API, structured JSON output |
| Gemini Vision | Medium | Same API, different prompt |
| Triage calculator | Easy | Weighted sum → threshold → label |
| Firestore CRUD | Easy | Firebase SDK is well-documented |
| Leaflet map | Easy | Free, well-documented, React wrapper available |
| Socket.IO | Medium | python-socketio + socket.io-client are plug-and-play |
| FastAPI routers | Easy | Standard Python web framework |
| Dashboard layout | Medium | CSS Grid + sidebar pattern |

### Stretch (Attempt After Core)

| Feature | Difficulty | Why Stretch |
|---|---|---|
| PWA offline queue | Hard | Service Workers are tricky |
| Push notifications | Medium | FCM setup has several steps |
| Heatmap layer | Medium | Needs Leaflet heatmap plugin |
| Volunteer coordination | Medium | It's essentially a task board |
| AI deduplication | Medium | Gemini embeddings API is simple, comparison logic is not |

### Skip for Hackathon

| Feature | Why Skip |
|---|---|
| Social media ingestion | Twitter/X API is expensive and complex |
| SMS alerts (Twilio) | Costs money |
| PostgreSQL + PostGIS | Firestore is faster to build with |
| 3D terrain visualization | Cool but not essential |
| Kubernetes deployment | Use Vercel + Railway instead |

---

## 16. Hackathon Demo Script (5 Minutes)

### Slide 1: The Problem (30s)
"In 2024, natural disasters affected 230 million people globally. The #1 killer isn't the disaster — it's the **information gap** between victims and responders. Reports come in through phone calls, social media, and word of mouth. Responders are overwhelmed. Resources go to the wrong places. People die waiting."

### Slide 2: The Solution (30s)
"CrisisMind bridges this gap. Citizens report emergencies in one tap — with auto GPS and photo evidence. Our AI triages every report instantly. Authorities get a real-time command center. Resources go where they're needed. No one gets overlooked."

### Live Demo (2.5 min)
1. **Open phone** → Submit a report (photo of fire/flood + auto GPS)
2. **Switch to laptop** → Command center. Report appears in real-time via WebSocket. 🔴 IMMEDIATE triage.
3. **Click the incident** → Show AI analysis: "Building fire detected, 3 people visible, road accessible"
4. **Stage resource allocation** → Fire brigade simulated assignment, estimated transit calculated (demonstration only)
5. **Back to phone** → Push notification: "Help dispatched. Fire Brigade Unit 1 arriving in 12 minutes."
6. **Show the map** → Multiple incidents, heatmap showing cluster in Sector 5
7. **Show triage in action** → 5 incidents, sorted by triage level. IMMEDIATE first, MONITOR last.

### Slide 3: Tech Architecture (30s)
Single architecture diagram showing: React → Socket.IO → FastAPI → Gemini AI → Firestore → Firebase Push

### Slide 4: Impact (30s)
"CrisisMind reduces triage time from 15 minutes (manual) to 3 seconds (AI). Tested with 50 simulated incidents across 6 disaster types. Designed for municipal-level deployment."

### Slide 5: What's Next (30s)
"Drone imagery integration. Government NDMA API feed. Satellite flood detection. District-level pilot with a municipal corporation."

---

> **This document is the single source of truth for building CrisisMind. Everything starts here.**
