# CRISISMIND 3.0 — AI & MACHINE LEARNING DOCUMENTATION
## Predictive Modeling, Synthetic Benchmark & Evaluation Audit

**Project:** CrisisMind 3.0  
**Team:** ResQGrid (Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke)  
**Primary Model Artifact:** `backend/models/flood_model_v1.joblib`  
**Metadata & Metrics Record:** `backend/models/flood_model_metadata.json`  
**Benchmark Dataset:** `backend/data/synthetic_flood_benchmark.csv`  

---

> [!IMPORTANT]
> ### Critical AI/ML Research & Prototype Notice
> **CrisisMind 3.0 is an academic/research decision-support prototype.**
> - **Synthetic Benchmark Training & Evaluation:** Machine learning training, cross-validation, and holdout evaluation use the **CrisisMind Synthetic Hydrology Benchmark v1** (`backend/data/synthetic_flood_benchmark.csv`).
> - **No Real-World Validation or Calibration:** The models have **not** been calibrated or validated against live multi-hazard casualty events or operational meteorological/hydrological gauge networks.
> - **Experimental Decision-Support Indicators:** Model outputs represent experimental decision-support indicators for comparative research, NOT verified emergency predictions or certified early warnings.
> - **Human Coordinator Review Required:** Model outputs are strictly advisory; all incident assessments require human coordinator verification before any simulated response.

---

## 1. Problem Formulation & Machine Learning Task

CrisisMind 3.0 approaches flood hazard triage as a supervised multi-class classification problem. Given a vector of ten hydro-meteorological, topological, and geographic variables, the model estimates the probability distribution across three distinct hazard tiers:
- **Low Risk ($y = 0$):** Minimal localized surface runoff; normal municipal drainage adequate.
- **Medium Risk ($y = 1$):** Water accumulation in low-lying zones; localized street waterlogging.
- **High Risk ($y = 2$):** Severe inundation; rapid river level rise; imminent life and property hazard requiring immediate tactical prioritization.

---

## 2. Feature Space Specification

The model consumes 10 continuous and binary features designed to represent realistic environmental conditions:

| Feature Name | Type | Physical Units | Valid Range | Physical Significance in Hydrology |
| :--- | :--- | :--- | :--- | :--- |
| `rainfall_mm` | Continuous | Millimeters (mm) | 0.0 – 500.0 | Cumulative surface precipitation volume |
| `temperature_c` | Continuous | Celsius (°C) | -10.0 – 50.0 | Evaporation rate and atmospheric context |
| `humidity_pct` | Continuous | Percentage (%) | 0.0 – 100.0 | Atmospheric saturation indicator |
| `river_level_m` | Continuous | Meters (m) | 0.0 – 15.0 | Proximity to river bank overflow threshold |
| `drainage_capacity_pct`| Continuous| Percentage (%) | 0.0 – 100.0 | Urban stormwater conveyance efficiency |
| `elevation_m` | Continuous | Meters ASL | 0.0 – 1000.0 | Topological height relative to sea level |
| `slope_deg` | Continuous | Degrees (°) | 0.0 – 45.0 | Topographic gradient dictating water runoff velocity |
| `soil_saturation_pct` | Continuous | Percentage (%) | 0.0 – 100.0 | Infiltration capacity (wet ground cannot absorb rain)|
| `distance_to_water_m` | Continuous | Meters (m) | 0.0 – 5000.0 | Linear distance to nearest river, canal, or lake |
| `historical_flood_occurred`| Binary | {0, 1} | 0 or 1 | Chronic flood vulnerability flag |

---

## 3. Dataset Synthesis & Data Leakage Audit (Phase 4.1)

### 3.1 Synthetic Dataset Generation Methodology
Because real-world sensor datasets for multi-variable catastrophic flood events are scarce and often unstandardized, CrisisMind generated a controlled benchmark dataset (`synthetic_flood_benchmark.csv`):
- **Total Records:** 3,000 synthetic observations
- **Split Scheme:** Stratified 80/20 split (2,400 Training samples, 600 Holdout Test samples)
- **Random Seed:** 42 (fixed across all data generation and split pipelines to guarantee complete reproducibility)

### 3.2 Target Generation Formula
The target labels were assigned using a continuous hydrological composite index ($HCI$) with non-deterministic Gaussian noise ($\epsilon \sim \mathcal{N}(0, 0.08)$):

$$HCI = 0.35 \cdot \tilde{R} + 0.25 \cdot \tilde{L}_{river} + 0.15 \cdot \tilde{S}_{soil} + 0.10 \cdot (1 - \tilde{D}_{drain}) + 0.10 \cdot (1 - \tilde{E}_{elev}) + 0.05 \cdot H_{hist} + \epsilon$$

Where variables denoted with a tilde ($\tilde{X}$) are min-max normalized representations of their raw physical scales.

**Class Assignment Thresholds:**
- $HCI < 0.38 \implies \textbf{Low Risk}$ (1,209 total samples, 40.3%)
- $0.38 \le HCI < 0.65 \implies \textbf{Medium Risk}$ (1,502 total samples, 50.1%)
- $HCI \ge 0.65 \implies \textbf{High Risk}$ (289 total samples, 9.6%)

### 3.3 Leakage Safeguards (Phase 4.1 Audit Verification)
During the Phase 4.1 technical audit, the dataset was rigorously scrutinized:
1. **Zero Target Leakage:** The target classification column was computed exclusively after feature vectors were synthesized and was excluded from all training feature matrices.
2. **Train/Test Isolation:** Normalization scalers (`StandardScaler`) were fit strictly on the training partition (2,400 rows) and applied to the test partition (600 rows) without refitting, eliminating data leakage.
3. **No Correlated Duplicate Rows:** Verified zero duplicate records across the train/test boundary.
4. **Explicit Synthetic Labelling:** Every CSV header and API response payload carries the explicit marker `is_synthetic: true`.

---

## 4. Model Training, Comparison & Selection

Three candidate machine learning architectures were trained using 5-fold stratified cross-validation on the training set and evaluated on the holdout test set:

```
+-----------------------------------------------------------------------------------------------------------------+
|                                           MODEL BENCHMARK COMPARISON TABLE                                      |
+------------------------------+--------------------+---------------+---------------+-------------------+---------+
| Architecture                 | 5-Fold CV Macro F1 | Test Accuracy | Test Macro F1 | Test Macro Recall | ROC-AUC |
+------------------------------+--------------------+---------------+---------------+-------------------+---------+
| LogisticRegression (Selected)| 0.7726 ± 0.0133    | 77.33%        | 0.7648        | 0.8233            | 0.9205  |
| GradientBoostingClassifier   | 0.7746 ± 0.0279    | 76.67%        | 0.7593        | 0.7448            | 0.9097  |
| RandomForestClassifier       | 0.7564 ± 0.0238    | 74.00%        | 0.7322        | 0.7798            | 0.9001  |
+------------------------------+--------------------+---------------+---------------+-------------------+---------+
```

### Detailed Class-Wise Performance (Selected Logistic Regression Pipeline)

```
              precision    recall  f1-score   support
         Low     0.7920    0.8182    0.8049       242
      Medium     0.8178    0.7033    0.7563       300
        High     0.5978    0.9483    0.7333        58

    accuracy                         0.7733       600
   macro avg     0.7359    0.8233    0.7648       600
weighted avg     0.7861    0.7733    0.7737       600
```

### Confusion Matrix on Holdout Test Set (600 Samples)
```
                Predicted Low    Predicted Medium    Predicted High
Actual Low           198                44                  0
Actual Medium         52               211                 37
Actual High            0                 3                 55
```

### Synthetic Benchmark Error Analysis (Simulated Risk Prioritization)
Within the synthetic benchmark holdout split (600 samples), the classification thresholds were optimized to penalize simulated High-Risk false negatives:
- The selected model achieved a **94.83% High-Risk Recall on synthetic test samples** (identifying 55 out of 58 synthetic High-risk samples).
- Within this synthetic holdout dataset, zero synthetic High-Risk samples were classified as Low Risk, and zero synthetic Low-Risk samples were classified as High Risk. Classification ambiguity occurred strictly between adjacent tiers (`Low` $\leftrightarrow$ `Medium` or `Medium` $\leftrightarrow$ `High`).
- *Important Operational Boundary:* These metrics reflect performance strictly on mathematically synthesized feature distributions. Because real-world multi-hazard disasters introduce unmodeled debris, sudden infrastructure failures, and sensor dropouts, these synthetic benchmark results must not be cited as evidence of real-world life-saving effectiveness or operational life-safety validation.

---

## 5. Feature Importance & Explainability

Normalized relative feature weights derived from model coefficients:

```
Feature                       Importance (%)   Visual Representation
-------------------------------------------------------------------------
rainfall_mm                   30.74%           [==============================]
river_level_m                 21.86%           [=====================]
historical_flood_occurred      9.98%           [==========]
elevation_m                    9.04%           [=========]
soil_saturation_pct            7.94%           [========]
drainage_capacity_pct          7.92%           [========]
slope_deg                      6.02%           [======]
distance_to_water_m            4.71%           [=====]
humidity_pct                   1.39%           [=]
temperature_c                  0.40%           []
```

---

## 6. Hybrid Risk Scoring Architecture

CrisisMind 3.0 does not rely solely on machine learning. It integrates a **Hybrid Decision Framework**:

```
                              [Citizen Incident Intake]
                                          |
                     +--------------------+--------------------+
                     |                                         |
                     v                                         v
        [Deterministic Rule Engine]               [ML Inference Engine]
        - Disaster baseline points                - 10-feature vector
        - Emergency keyword scanning              - Scikit-learn Logistic Regression
        - Real-time weather multiplier            - Class probability distribution
        - Visual computer vision adjustment       - High-risk recall sensitivity
                     |                                         |
                     v                                         v
          Crisis Score (0-100)                     Predicted Hazard Tier
          Explainability Tags                      Model Confidence Bar
                     |                                         |
                     +--------------------+--------------------+
                                          |
                                          v
                           [Coordination Review Queue]
                           - Side-by-side presentation
                           - Coordinator verifies or overrides
                           - Zero autonomous dispatch
```

---

## 7. Multilingual AI Voice Understanding & Structured Extraction

To support citizens during hands-busy or high-stress disaster situations, CrisisMind 3.0 provides voice-driven structured emergency extraction (`backend/services/voice_extraction_service.py` via `POST /api/v3/voice/extract`):

### 7.1 Extraction Architecture & Schema
- **Primary Model:** Gemini 2.5 Flash (`DEFAULT_VOICE_MODEL = "gemini-2.5-flash"`).
- **Target Schema (`VoiceExtractedData`):** Enforces a strict Pydantic structure extracting:
  - `disaster_type`: Canonical disaster classification (Flood, Fire, Earthquake, Cyclone, or null).
  - `location`: Specific street, neighborhood, or landmark extracted from speech.
  - `incident_description`: Clean factual summary of the emergency.
  - `people_affected` & `people_trapped`: Extracted integer counts (strictly returns `None` if unmentioned; never assumes 0).
  - `vulnerable_people`: Identified demographic categories (children, elderly, hospital patients, mobility-impaired).
  - `urgency`: Assessed triage level (`Low`, `Moderate`, `High`, `Very High`).
  - `road_accessibility`: Road condition indicators (`Blocked`, `Impassable`, `Flooded`, `Clear`, or null).
  - `missing_information` & `clarification_questions`: Contextual follow-up questions generated in the citizen's spoken language (`mr-IN`, `hi-IN`, or `en-IN`).

### 7.2 Deterministic Multilingual Fallback
If the Gemini API key is unconfigured, rate-limited, or network connectivity is severed, the service automatically engages an offline-capable, deterministic rule-based extractor:
- Evaluates language-specific regex dictionaries for Marathi, Hindi, and English disaster vocabulary, Devanagari numerals, and urgency markers.
- Extracts parameters with transparent attribution (`provider: "deterministic_fallback"`), ensuring zero application crashes during external API outages.

### 7.3 Speech Recognition vs. Backend AI Boundary
- **Speech-to-Text Layer:** Voice transcription is handled locally in the citizen's browser via the Web Speech API (`window.SpeechRecognition`). Depending on browser vendor and OS configuration, speech audio may be processed externally by the browser provider's speech recognition service.
- **Backend AI Layer:** CrisisMind backend servers receive strictly textual transcripts. CrisisMind does not intentionally store raw microphone audio on its backend. Browser or operating-system speech services may process audio externally, depending on their configuration. Manual text reporting remains available.
- **Human Review Safeguard:** Extracted fields are displayed in `VoiceReviewPanel.jsx` as an editable form. No voice transcript is ever committed to the database without explicit citizen confirmation and review.

---

## 8. Authenticated Read-Only Admin Voice Assistant

Command coordinators can query operational disaster intelligence through voice or text inquiries (`backend/services/admin_voice_service.py` via `POST /api/v3/voice/admin-query`):

### 8.1 Security & Role-Based Access Control
- Strictly enforces `require_responder_or_admin`. Unauthenticated requests receive HTTP 401; unauthorized roles (citizen, volunteer) receive HTTP 403.
- Rate-limited to 30 requests/minute per client IP via an in-memory sliding window limiter.

### 8.2 Read-Only Intent Classification
Queries in Marathi, Hindi, or English are mapped to an allowlist of read-only operational intents:
1. `incident_summary`: Aggregated counts of total, active, and pending emergencies.
2. `critical_incidents`: High-severity incidents requiring tactical coordinator attention.
3. `pending_reviews`: Unreviewed incident submissions in the human review queue.
4. `coordination_telemetry`: Operational resource capacity and deployed equipment summaries.
5. `analytics_summary`: System performance metrics and hazard distribution summaries.
6. `activity_logs`: Immutable coordinator review action trails.

### 8.3 Absolute Mutation Refusal
Commands attempting state modification (`approve`, `reject`, `dispatch`, `assign`, `delete`, `resolve`, or their Marathi/Hindi counterparts like `मंजूर`, `हटवा`, `रद्द`) are intercepted and unconditionally refused with standardized safety notices:
*"Voice commands cannot alter database records, modify reviews, or deploy simulated resources. Please execute verified actions manually in the authorized workflow."*

### 8.4 Ephemeral Session History
Conversation history is maintained exclusively in ephemeral React component state (`sessionHistory`). Client-side sanitization strips citizen tracking tokens, 10-digit phone numbers, and authentication bearer tokens before saving. All history is discarded upon browser tab closure.

---

## 9. Computer Vision & Photographic Damage Assessment

Incoming citizen incident photographs are evaluated through a hybrid visual defense and scoring pipeline (`backend/services/image_analyzer.py` and `backend/routers/analysis.py`):
- **Image Decompression Defense:** Inspects file headers and pixel dimensions using Pillow before processing. Images exceeding 25 megapixels are rejected to protect server memory against decompression bomb attacks.
- **Active Operational Visual Adjustment:** The active triage pipeline evaluates basic visual cues (e.g., color histograms for smoke/fire dominance or surface water patterns) to produce a conservative, additive score adjustment: **+5 points** when an elevated visual signal is detected, and **0 points** otherwise. This adjustment is transparently recorded in the factor breakdown (`factors["visual_adjustment"] = 5`) without overriding core text and environmental factors.
- **Separate Multi-Hazard Engine Configuration:** In the separate, standalone scoring configuration defined in `backend/services/crisis_engine.py`, the `visual_damage` factor has a maximum weight of 20 points (scored from 0 to 20 based on qualitative damage level or hazard probability). This standalone configuration is distinct from and not combined with the active operational pipeline's +5 adjustment.

---
*Verified against CrisisMind 3.0 codebase, November 2026.*

