# CrisisMind 3.0 — Academic Submission Package

**Project Title:** CrisisMind 3.0: AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Project Tagline:** *“Speak. Understand. Analyse. Prioritise. Coordinate.”*  
**Evaluation Event:** Avishkar Research Convention 2026 / Academic Capstone Review  
**Repository Location:** `C:\Users\prana\CrisisMind`  
**Active Git Branch:** `feature/crisismind-v2`  
**Git Commit HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Package Compilation Date:** November 25, 2026  

---

## 1. Project Research & Engineering Team

All four team members and their respective domain leadership responsibilities:

1. **Pranav Badgujar** — System Architecture, Backend Engineering & Cybersecurity Implementation Lead
2. **Swarangi Parab** — Machine Learning Pipeline, Vernacular Voice Ingestion & Citizen Experience Lead
3. **Sanskruti Shinde** — Tactical UI/UX Architecture, Digital Twin Lab & Command Dashboard Lead
4. **Vaishnavi Thamke** — Quality Assurance, Security Auditing, Test Automation & Sign-Off Lead

---

## 2. Executive Project Overview

During sudden catastrophic events—such as urban floods, industrial fires, earthquakes, and cyclones—traditional emergency response workflows suffer from communication bottlenecks, cognitive overload, and information vacuums.

**CrisisMind 3.0** is an academic research prototype engineered to bridge the critical gap between citizen distress reporting and rapid tactical emergency dispatch:
- **Vernacular Ingestion:** Voice distress audio in English, Hindi (हिन्दी), and Marathi (मराठी) with Web Speech API integration, human-in-the-loop transcript review, and anonymous tracking tokens (`CM-XXXXXXXX`).
- **Explainable Prioritization:** Transparent 0–100 Crisis Priority Score (CPS) based on a verified five-factor additive point system ($S + P + U + V + A \le 100$), eliminating black-box skepticism.
- **Tactical Command Center:** Real-time incident radar over authenticated WebSockets, spatiotemporal clustering (500m/30min window), and interactive Leaflet GIS geocoding.
- **Simulation Labs:** 10×10 cellular automaton flood diffusion modeling (Digital Twin) and multi-hub 0/1 knapsack resource allocation (+3.5% coverage gain, 369.2 km simulated transit detour proxy reduction).
- **Resilient Cyber Posture:** Full remediation of SEC-01 through SEC-07 (signed HMAC-SHA256 CSRF protection, Cross-Site WebSocket Hijacking origin defense, persistent token revocation, and offline-first IndexedDB v2 background sync with UUID idempotency).

---

## 3. Package Contents & Deliverables Directory

This submission package (`CRISISMIND_3_0_AVISHKAR_FINAL_SUBMISSION.zip`) contains 10 verified academic deliverables organized into clean subdirectories:

```
FINAL_SUBMISSION/
├── PDF/
│   ├── CRISISMIND_3_0_FINAL_PROJECT_REPORT.pdf             (17 pages · 489 KB)
│   ├── CRISISMIND_3_0_TECHNICAL_ARCHITECTURE.pdf           (11 pages · 288 KB)
│   ├── CRISISMIND_3_0_FINAL_TESTING_AND_SECURITY_SUMMARY.pdf(5 pages · 260 KB)
│   ├── CRISISMIND_3_0_VIVA_QUESTIONS_AND_ANSWERS.pdf       (10 pages · 329 KB)
│   ├── CRISISMIND_3_0_FINAL_DEMONSTRATION_SIGNOFF.pdf      (6 pages · 277 KB)
│   ├── CRISISMIND_3_0_PRESENTATION_OUTLINE.pdf             (6 pages · 262 KB)
│   └── CRISISMIND_3_0_TEAM_PRESENTATION_SCRIPT.pdf         (5 pages · 228 KB)
├── PRESENTATION/
│   ├── CRISISMIND_3_0_AVISHKAR_PRESENTATION.pptx           (12 slides · 185 KB)
│   └── CRISISMIND_3_0_SPEAKER_NOTES.md                     (247 lines · 19 KB)
└── README_FINAL_SUBMISSION.md                              (This Package Guide)
```

### Deliverables Breakdown

| Directory / Filename | Pages / Slides | File Size | Description & Academic Purpose |
| :--- | :---: | :---: | :--- |
| **`PDF/CRISISMIND_3_0_FINAL_PROJECT_REPORT.pdf`** | 17 Pages | 489,970 B | Primary Academic Project Dossier (Problem, Methodology, Architecture, Evaluation, Disclaimers). |
| **`PDF/CRISISMIND_3_0_TECHNICAL_ARCHITECTURE.pdf`** | 11 Pages | 288,459 B | Engineering Blueprint, 4-tier pipeline, database schemas, and SEC-01–07 cybersecurity specifications. |
| **`PDF/CRISISMIND_3_0_FINAL_TESTING_AND_SECURITY_SUMMARY.pdf`** | 5 Pages | 259,769 B | Quality Assurance Scorecard documenting all 572 automated test assertions across 3 isolated testing tiers. |
| **`PDF/CRISISMIND_3_0_VIVA_QUESTIONS_AND_ANSWERS.pdf`** | 10 Pages | 329,850 B | Defense Guide containing 32 technical examiner Q&As covering AI triage, offline sync, and security. |
| **`PDF/CRISISMIND_3_0_FINAL_DEMONSTRATION_SIGNOFF.pdf`** | 6 Pages | 276,632 B | Formal Demonstration Sign-Off Certificate with real Chrome IndexedDB & WebSocket DOM evidence. |
| **`PDF/CRISISMIND_3_0_PRESENTATION_OUTLINE.pdf`** | 6 Pages | 261,573 B | 12-Slide deck visual blueprint and layout guidelines for evaluators. |
| **`PDF/CRISISMIND_3_0_TEAM_PRESENTATION_SCRIPT.pdf`** | 5 Pages | 227,963 B | 10-minute 4-member oral script with exact slide transition cues and time allocations. |
| **`PRESENTATION/CRISISMIND_3_0_AVISHKAR_PRESENTATION.pptx`** | 12 Slides | 184,737 B | 16:9 widescreen presentation deck with embedded verified dashboard screenshot (`media_0.png`). |
| **`PRESENTATION/CRISISMIND_3_0_SPEAKER_NOTES.md`** | 290 Lines | 22,548 B | Synchronized speaker notes, key technical terms, transition scripts, and defense quick-reference. |

---

## 4. Recommended Evaluator Reading Order

For a logical and comprehensive review of CrisisMind 3.0, evaluators are advised to follow this reading sequence:

1. **`README_FINAL_SUBMISSION.md`** (This Document)  
   *Orientation, team roster, package contents, and academic boundaries.*
2. **`PDF/CRISISMIND_3_0_FINAL_PROJECT_REPORT.pdf`**  
   *Comprehensive academic dossier covering problem statement, system design, testing evidence, and research impact.*
3. **`PDF/CRISISMIND_3_0_TECHNICAL_ARCHITECTURE.pdf`**  
   *Deep-dive into the four-tier architecture, API contracts, SQLite WAL mode, and defense-in-depth security mitigations.*
4. **`PDF/CRISISMIND_3_0_FINAL_TESTING_AND_SECURITY_SUMMARY.pdf`**  
   *Verification methodology distinguishing isolated unit tests, automated API tests, and real browser E2E tests.*
5. **`PDF/CRISISMIND_3_0_FINAL_DEMONSTRATION_SIGNOFF.pdf`**  
   *Formal engineering sign-off with empirical IndexedDB sync logs, live WebSocket update verification, and SHA-256 database hashes.*
6. **`PDF/CRISISMIND_3_0_VIVA_QUESTIONS_AND_ANSWERS.pdf`**  
   *Examiner technical defense reference with 32 structured questions on AI ethics, explainability, and cyber resilience.*
7. **`PRESENTATION/CRISISMIND_3_0_AVISHKAR_PRESENTATION.pptx` & `SPEAKER_NOTES.md`**  
   *Visual slide deck and rehearsed 10-minute presentation delivery script for oral defense staging.*

---

## 5. Team Presentation Distribution & Timings

Based on the verified presentation script (`CRISISMIND_3_0_TEAM_PRESENTATION_SCRIPT.md`) and synchronized speaker notes (`CRISISMIND_3_0_SPEAKER_NOTES.md`), oral delivery is partitioned across the four team members.

### Slide Timing Breakdown & Reconciliation

- **Unconstrained Rehearsal Sum:** **13 Minutes 15 Seconds** (795 seconds sum of detailed slide cues; or ~12:00 – 12:15 when estimated by high-level script parts).
- **Target Presentation Window:** **10 Minutes 30 Seconds** (630 seconds, followed by 5-minute live sandbox demonstration and 5-minute viva defense).
- **Pacing Compression Strategy:** Presenters achieve the 10:30 target by applying a 165-second pacing reduction across slides (e.g. trimming 10–20s of conversational pleasantries and background context per slide) without deleting technical topics or compromising depth.

| Slide # | Slide Title | Assigned Speaker | Rehearsal Cue | Target Slot | Core Technical Topic |
| :---: | :--- | :--- | :---: | :---: | :--- |
| **01** | Title & Team Introduction | **Pranav Badgujar** | 0:45 | 0:35 | Project vision, Avishkar context, 4-member introduction. |
| **02** | Urban Disaster Bottlenecks | **Pranav Badgujar** | 1:15 | 0:55 | Vernacular friction, cognitive overload, cellular tower outages. |
| **03** | Proposed Solution Ecosystem | **Pranav Badgujar** | 1:00 | 0:50 | 4 Pillars: Zero-friction portal, explainable CPS, radar, edge sync. |
| **04** | Technical Pipeline Blueprint | **Pranav Badgujar** | 1:00 | 0:45 | 4-Tier decoupled architecture, HMAC CSRF, SQLite WAL. |
| **05** | Citizen Portal & Voice Triage | **Swarangi Parab** | 1:15 | 1:00 | Multilingual NLP (EN/HI/MR), human-in-the-loop review, tracking. |
| **06** | Explainable AI & 5-Factor CPS | **Swarangi Parab** | 1:15 | 1:00 | Additive formula $S+P+U+V+A\le 100$, Gemini vs Scikit-learn separation. |
| **07** | Command Center & Live Radar | **Sanskruti Shinde** | 1:15 | 1:00 | Live radar WebSockets, sub-1.5s DOM updates, GIS map, clustering. |
| **08** | Digital Twin & Knapsack Optimizer | **Sanskruti Shinde** | 1:15 | 1:00 | 10×10 cellular flood spread, 0/1 knapsack proxy, 369.2 km detour proxy. |
| **09** | Offline Sync & Cybersecurity | **Vaishnavi Thamke** | 1:15 | 1:00 | IndexedDB v2 PWA, UUID idempotency (replay vs 409), CSWSH origin guard. |
| **10** | Empirical QA & Test Results | **Vaishnavi Thamke** | 1:15 | 1:00 | 3-Tier testing (469 Pytest + 81 security + 22 client + browser E2E). |
| **11** | Innovation, Limits & Roadmap | **Vaishnavi Thamke** | 1:00 | 0:50 | Implemented vs prototype boundaries, LoRa mesh radio, CAP agency GIS. |
| **12** | Conclusion & Defense Hand-Off | **Vaishnavi Thamke** | 0:45 | 0:35 | Impact summary, team attribution, academic disclaimer, Q&A transition. |

**Total Duration:** **13 min 15 sec (Rehearsal) ➔ 10 min 30 sec (Target Delivery)**  
*(Followed by 5-minute live sandbox laptop demonstration and 5-minute viva defense).*

---

## 6. Security, Privacy & Integrity Guarantees

- **Zero Sensitive Data:** All demonstration account passwords, API keys, JWT bearer tokens, and complete tracking tokens have been scrubbed or masked across all included files.
- **Excluded Assets:** This submission package excludes production/demo databases, database backups, `.env` configuration files, `node_modules/`, Python virtual environments (`venv/`), `.git/` metadata, and local cache directories.
- **Database & Source Protection:** The production database (`backend/crisismind.db`, SHA-256: `b56f3ffb...`), backup database (SHA-256: `18b55d50...`), and protected startup scripts remain 100% untouched.

---

## 7. Mandatory Academic Prototype Disclaimer

> [!IMPORTANT]
> **ACADEMIC PROTOTYPE NOTICE:**  
> CrisisMind 3.0 is an academic decision-support prototype engineered and submitted for evaluation at the **Avishkar Research Convention**.  
> All simulated disaster incidents, weather feeds, satellite imagery overlays, and vehicle resource dispatches are synthetic scenarios designed for controlled academic demonstration. The platform does not dispatch live emergency fleets, contact public safety answering points (PSAPs), or claim production emergency management certification.
