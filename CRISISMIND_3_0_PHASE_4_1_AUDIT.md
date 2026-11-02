# CRISISMIND 3.0 — PHASE 4.1 VERIFICATION AUDIT
## EVALUATED AI/ML PREDICTION ENGINE VERIFICATION & HARDENING

**Project:** CrisisMind – AI-Assisted Multi-Disaster Emergency Decision Support System  
**Team:** ResQGrid  
**Branch:** `feature/crisismind-v2`  
**Base Commit:** `1023716` (`feat(v3): add evaluated machine learning prediction engine`)  
**Audit Date:** November 2026  
**Status:** **Audit Completed & Corrections Applied**  

---

## 1. Executive Summary & Audit Overview

This technical audit conducted an independent verification of CrisisMind 3.0 Phase 4 (Evaluated AI/ML Prediction Engine), inspecting dataset synthesis, target label rules, metric calculations, data leakage risks, probability calibration claims, explainability mechanics, security controls, and frontend user transparency.

The audit verified that:
1. **No Data Leakage:** Features and targets were evaluated; no single feature directly or indirectly reveals the target label (maximum Pearson correlation is 0.558 with `rainfall_mm`). The train/test split has 0 duplicate or overlapping samples. Preprocessing scalers are fitted solely on training folds.
2. **Metric Recalculation:** The model artifact (`flood_model_v1.joblib`) was evaluated on the 600-sample holdout test partition. The recalculated metrics match the saved metadata exactly with zero discrepancies.
3. **Artifact Path Isolation Bug Identified & Fixed:** When unit tests executed `train_and_evaluate_pipeline(..., model_dir=tmp_dir)`, the function ignored `model_dir` during file serialization and overwrote the root model artifact. This was corrected so isolated test runs no longer touch production model files.
4. **Probability Calibration Clarification:** The model uses standard Logistic Regression softmax probabilities; no secondary post-hoc calibration (e.g., Platt scaling or isotonic regression) was fitted. Misleading claims of "calibrated probabilities" were corrected across API docstrings, UI labels, and reports to accurately specify **"model predicted probabilities"**.
5. **Signed Log-Odds Explainability:** Local feature contributions were refined to use signed model log-odds coefficients ($\beta_{\text{high}} \times z$), correctly attributing mitigating factors (such as high elevation or high drainage capacity) as reducing flood risk.
6. **Denial-of-Service Hardening on Retraining:** The administrative retraining endpoint (`/api/v3/ml/retrain`) was hardened with an in-memory execution mutex (`_RETRAIN_LOCK`) and a 30-second cooldown window to prevent CPU/memory exhaustion attacks.

---

## 2. Dataset and Target Verification

### Target Label Generation Mechanics
The synthetic dataset generator in [`backend/services/model_training_service.py`](file:///C:/Users/prana/CrisisMind/backend/services/model_training_service.py) constructs a non-linear latent hydrology risk index:

$$\begin{aligned}
\text{Latent Risk} = & \ 0.28 \cdot \bar{r} + 0.22 \cdot \bar{l} + 0.14 \cdot \bar{e}_{\text{def}} + 0.12 \cdot \bar{d}_{\text{def}} + 0.08 \cdot \bar{w}_{\text{prox}} \\
& + 0.06 \cdot \bar{s}_{\text{flat}} + 0.06 \cdot h + 0.45 \cdot (\bar{r} \cdot \bar{m}_{\text{soil}}) + \epsilon
\end{aligned}$$

Where:
- $\bar{r}$: Normalized rainfall ($r / 150.0$)
- $\bar{l}$: Normalized river stage level ($(l - 1.0) / 6.0$)
- $\bar{e}_{\text{def}}$: Elevation deficit ($\max(0, 1 - e/450.0)$)
- $\bar{d}_{\text{def}}$: Drainage deficit ($\max(0, 1 - d/100.0)$)
- $\bar{w}_{\text{prox}}$: Watercourse proximity ($\max(0, 1 - \text{dist}/1500.0)$)
- $\bar{s}_{\text{flat}}$: Flatness indicator ($\max(0, 1 - \text{slope}/15.0)$)
- $h$: Historical flood indicator ($\{0, 1\}$)
- $\bar{r} \cdot \bar{m}_{\text{soil}}$: Antecedent soil moisture-precipitation interaction term
- $\epsilon \sim \mathcal{N}(0, 0.08^2)$: Independent stochastic environmental noise

Target labels are discretized using calibrated quantiles:
- $\text{Latent Risk} < 0.38 \implies \textbf{Low (0)}$
- $0.38 \le \text{Latent Risk} < 0.70 \implies \textbf{Medium (1)}$
- $\text{Latent Risk} \ge 0.70 \implies \textbf{High (2)}$

### Data Leakage & Duplicate Audit Results
- **Total Samples:** 3,000 records.
- **Duplicate Rows:** **0** (all 3,000 feature tuples are unique).
- **Target Correlation Analysis:**
  - `rainfall_mm`: $r = +0.5577$
  - `river_level_m`: $r = +0.4160$
  - `historical_flood_occurred`: $r = +0.2948$
  - `elevation_m`: $r = -0.2644$
  - `distance_to_water_m`: $r = -0.1591$
  - `drainage_capacity_pct`: $r = -0.1324$
  - `slope_deg`: $r = -0.1052$
  - `soil_saturation_pct`: $r = +0.0752$
  - `temperature_c`: $r = +0.0221$
  - `humidity_pct`: $r = -0.0134$
- **Target Leakage Assessment:** Passed. No individual feature has $|r| > 0.56$. Noise prevents deterministic boundary inversion.
- **Train/Test Disjointness:** Train set (2,400 samples) and holdout test set (600 samples) have **0 overlapping instances**.
- **Provenance Verification:** 100% of rows contain `"is_synthetic": 1` and `"provenance": "CrisisMind Synthetic Hydrology Benchmark v1"`.

---

## 3. Evaluation Metric Verification

The model artifact [`backend/models/flood_model_v1.joblib`](file:///C:/Users/prana/CrisisMind/backend/models/flood_model_v1.joblib) was independently loaded and evaluated on the holdout test set:

| Metric | Saved in Metadata | Recalculated from Artifact | Discrepancy |
| :--- | :---: | :---: | :---: |
| **Accuracy** | 0.7733 | 0.7733 | **0.0000 (Exact Match)** |
| **Macro F1** | 0.7648 | 0.7648 | **0.0000 (Exact Match)** |
| **Weighted F1** | 0.7737 | 0.7737 | **0.0000 (Exact Match)** |
| **Macro Precision** | 0.7359 | 0.7359 | **0.0000 (Exact Match)** |
| **Macro Recall** | 0.8233 | 0.8233 | **0.0000 (Exact Match)** |
| **Macro ROC-AUC (OvR)** | 0.9205 | 0.9205 | **0.0000 (Exact Match)** |
| **5-Fold CV Macro F1** | 0.7726 ± 0.0133 | 0.7726 ± 0.0133 | **0.0000 (Exact Match)** |

### Class-Wise Metrics (Holdout Test Split: 600 Samples)

| Class | Support | Precision | Recall | F1-Score |
| :--- | :---: | :---: | :---: | :---: |
| **Low (0)** | 242 | 0.7920 | 0.8182 | 0.8049 |
| **Medium (1)** | 300 | 0.8178 | 0.7033 | 0.7563 |
| **High (2)** | 58 | 0.5978 | 0.9483 | 0.7333 |
| **Macro Average** | **600** | **0.7359** | **0.8233** | **0.7648** |
| **Weighted Average** | **600** | **0.7861** | **0.7733** | **0.7737** |

### Verified Confusion Matrix (600 Samples)

$$\begin{array}{c|ccc}
\text{Actual \ Predicted} & \textbf{Pred Low} & \textbf{Pred Medium} & \textbf{Pred High} \\
\hline
\textbf{True Low (242)} & 198 & 44 & 0 \\
\textbf{True Medium (300)} & 52 & 211 & 37 \\
\textbf{True High (58)} & 0 & 3 & 55 \\
\end{array}$$

- **Zero Critical False Negatives:** Out of 58 severe flood cases, 55 were predicted as High, 3 as Medium, and **0 as Low**.

---

## 4. Probability Calibration Audit

- **Finding:** The model relies on scikit-learn's default `LogisticRegression.predict_proba()` (multinomial logit / softmax). While logistic regression is asymptotically calibrated under ideal log-odds conditions, no secondary empirical calibration (e.g. `CalibratedClassifierCV` via Platt scaling or isotonic regression) was fitted or verified with Brier scores.
- **Correction Applied:**  
  - Removed misleading references to "calibrated probabilities" across backend docstrings, router comments, and frontend UI components.
  - Replaced with accurate, scientifically defensible terminology: **"Model Predicted Probabilities"**.

---

## 5. Explainability Verification

### Global Feature Importance
Derived from normalized mean absolute standardized coefficients:
$$\text{Importance}_j = \frac{\frac{1}{K}\sum_{k=1}^K |\beta_{k, j}|}{\sum_i \left(\frac{1}{K}\sum_{k=1}^K |\beta_{k, i}|\right)}$$
Sum of importances equals $\mathbf{1.0000}$ ($100.0\%$).

### Local Factor Attribution
- **Finding:** Initial implementation multiplied standardized $z$-scores by unsigned absolute feature importances, causing high elevation ($z = +3.0$) to be marked as `"elevates_risk"`.
- **Correction Applied:** Updated [`backend/services/ml_prediction_service.py`](file:///C:/Users/prana/CrisisMind/backend/services/ml_prediction_service.py) to use the signed model log-odds coefficients ($\beta_{\text{high}} \times z$). High elevation and high drainage capacity now properly yield negative impact and are badged as `"mitigates_risk"`.
- **Causal Disclaimer:** Added an explicit user-facing notice in [`frontend/src/pages/MLIntelligenceLab.jsx`](file:///C:/Users/prana/CrisisMind/frontend/src/pages/MLIntelligenceLab.jsx):
  > `* Factor contributions represent statistical standardized log-odds relative to benchmark averages, not proven physical causation.`

---

## 6. Security and Reliability Hardening

### Retraining DoS Protection
- **Vulnerability Identified:** The `/api/v3/ml/retrain` endpoint could be invoked repeatedly or concurrently, causing high CPU/RAM usage.
- **Hardening Applied in `backend/routers/ml_prediction.py`:**
  1. **Concurrency Lock:** Non-blocking mutex `_RETRAIN_LOCK.acquire(blocking=False)`. Returns `HTTP 409 Conflict` if a retraining run is already active.
  2. **Cooldown Guard:** Enforces `RETRAIN_COOLDOWN_SECONDS = 30`. Returns `HTTP 429 Too Many Requests` if invoked within 30 seconds of a previous run.
  3. **Role Authorization:** Protected with `require_responder_or_admin` dependency.

### Artifact Injection & Input Validation
- Model paths are hardcoded constants (`MODEL_DIR / "flood_model_v1.joblib"`). No client-supplied path is accepted.
- Input features are validated at two stages:
  1. Pydantic bounds enforcement in `MLPredictionRequest`.
  2. Physical boundary clamping in `validate_features()`.

---

## 7. Verification Test Execution Results

```bash
python -m pytest backend/tests/test_ml_prediction_v3.py -v
======================= 21 passed, 1 warning in 10.54s =======================
```

Full application regression suite:
```bash
python -m pytest backend/tests -q
======================= 228 passed, 6 warnings in 13.93s ======================
```

Frontend quality verification:
```bash
npm --prefix frontend run lint
> oxlint
Found 0 warnings and 0 errors.

npm --prefix frontend run build
> vite build
✓ 150 modules transformed.
dist/index.html                     0.79 kB
dist/assets/index-CH0kwo61.css    193.79 kB
dist/assets/index-Bx2tRu-N.js   1,182.45 kB
✓ built in 855ms
```

---

## 8. Summary of Corrections Applied

1. **`backend/services/model_training_service.py`**:
   - Fixed model persistence path bug: uses `target_dir / "flood_model_v1.joblib"` so test fixtures no longer overwrite production artifacts.
2. **`backend/services/ml_prediction_service.py`**:
   - Updated probability terminology from "calibrated" to "model predicted".
   - Refined local factor attribution using signed log-odds coefficients ($\beta_{\text{high}} \times z$).
3. **`backend/routers/ml_prediction.py`**:
   - Implemented thread-safe concurrency lock and 30-second cooldown on `/retrain` (HTTP 409 / HTTP 429).
4. **`backend/tests/test_ml_prediction_v3.py`**:
   - Added `test_retraining_concurrency_and_cooldown` and verified signed directional attribution.
5. **`frontend/src/pages/MLIntelligenceLab.jsx` & `.css`**:
   - Updated UI labels from "Calibrated" to "Model Predicted".
   - Added causal caveat notice under factor contributions.
6. **`backend/models/flood_model_metadata.json`**:
   - Verified metadata matches test recalculation on 3,000 samples.
