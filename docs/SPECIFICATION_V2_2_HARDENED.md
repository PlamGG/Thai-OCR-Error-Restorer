# DuckerOCR-Restore-Thai — Development Specification (v2.2 Hardened -> Public Release v1.0)

> **การกำกับดูแลทางวิศวกรรม (Governance):** สเปกฉบับนี้อยู่ภายใต้การกำกับของ [CORE_RULES.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/CORE_RULES.md) ซึ่งเป็นแหล่งอ้างอิงกฎเดียว (Single Source of Truth) ของโครงการ การเปลี่ยนแปลงเกณฑ์ตัดสินใดๆ หลังจากสร้าง Git Tag `plan-v2.2-locked` ต้องบันทึกลงใน `CHANGELOG.md` เท่านั้น

---

## 1. Project Objective & Hard Constraints
- **Goal:** Upgrade the Thai Post-OCR text restoration pipeline using **100% Real-OCR Data** (zero synthetic noise) while keeping the system lightweight, 100% offline, and CPU-friendly.
- **Core Model:** Single-model architecture using **`ByT5-small` (300M)** via **Continual Fine-tuning** from the existing v1.0 checkpoint (contingent upon Gate 0 Early Pivot check).
- **Strict Out-of-Scope & Prohibitions (DO NOT DO):**
  - NO synthetic noise generation.
  - NO LLMs > 1B (e.g., Typhoon, OpenThaiGPT, Llama).
  - NO relaxation of Guard thresholds to artificially lower Guard Revert Rate (Safety metrics OR and DPR are absolute hard gates; Revert Rate is strictly subordinate).
  - NO adding new rules to `Stage 1.5 Confusion Matrix` derived from test sets (strict prohibition on Data Snooping).
  - NO tuning of Router or Guard thresholds on locked Test Sets (tune strictly on the Validation Set).
  - NO PyPI packaging yet (keep clean modular Python files).

---

## 2. Target Architecture
1. **Stage 1: Canonical Normalizer** *(KEEP 100%)* — Unicode NFC, `pythainlp` normalize, whitespace cleanup, decimal fix (`o.o5 -> 0.05`). **Applied to OCR Input ONLY.**
   - **Ground Truth Normalization Policy (R3):** Ground Truth (GT) across all splits (Train, Val, Test, Holdout, OOD) is normalized using ONLY: `Unicode NFC + Basic Whitespace Clean + Strip Control Characters`. Content-altering rules (decimal fixes, phinthu stripping) are **STRICTLY FORBIDDEN** on Ground Truth.
2. **Stage 1.5: Contextual Confusion Matrix** *(FREEZE -> ABLATION TEST TO REMOVE)* — Keep strictly frozen; run ablation in Phase 3 to drop if the fine-tuned model outperforms it. Note: Stage 1.5 carries known in-domain bias on the 569-line set; final ablation must be decided on the unbiased Validation set.
3. **Bypass Router** *(KEEP FAST RULES)* — Bypass equations, pure English lines, short lines (`len < 6`), and Dead Zone (unrecoverable garbage -> flag `NEEDS_REVIEW`).
4. **Neural Corrector** *(UPGRADE)* — Continual fine-tuned `ByT5-small` (300M) trained on Multi-OCR real errors + 25–30% Clean Identity.
5. **Safety Layer** *(HARD GATES — NEVER COMPROMISED)* — Hard Regex Number Guard + Semantic/Edit Radius Guard (`OR <= 1.5%`, `DPR >= 99.8%`). *(Note on DPR: Benchmark DPR evaluates Model Output vs Ground Truth Reference using Multiset Intersection; Safety Guard inside pipeline prevents number shifts between OCR Input and Output).*

---

## 3. Data Strategy (Multi-OCR, Near-Duplicate & Holdout)
### Sources & Licensing
- **Train / Val Sources:**
  1. `scb10x/ThaiOCRBench` (MUST exclude the 20 Scale 3 test document IDs AND the 10 Fresh Holdout IDs).
  2. `pepder/thai-ocr-text-images` (Single-line crops; map domain from `metadata.csv` category column, or classify as `General_Print` if untagged; group by source PDF prefix to prevent leakage). Check HF license tag first; record findings in `DATA_LICENSES.md`. If license is unclear, use for **training only** and exclude from public dataset redistribution.
- **In-Domain Test Set (LOCKED):** Original 20 documents (569 lines) from `scb10x/ThaiOCRBench`. Used exclusively for final performance reporting of the selected configuration. Forbidden to tune backwards.
- **Fresh Holdout Test Set (NEW & LOCKED):**
  - **Sampling Rule (100% Blind):** Randomly sample strictly **10 documents** from `scb10x/ThaiOCRBench` using a **fixed seed** as Step 0.1 of Phase 0, before running or viewing any OCR results.
  - **Domain & Volume Quota:** Stratified across 4 domains (2–3 docs per domain: Government, Finance, Academic, Retail Receipt), requiring total **Ground Truth lines $\ge 300$ lines** upfront (statistically guaranteeing $> 100$ clean lines based on the 43.8% baseline clean ratio).
  - **Usage:** Run strictly ONCE at the end of Phase 3 to re-confirm unadjusted performance. Forbidden to use for tuning.
- **Out-of-Domain (OOD) Test Set (LOCKED):** `openthaigpt/thai-ocr-evaluation` (strictly for final generalization eval, never train).

### Near-Duplicate & Template De-biasing (CRITICAL)
- **Line-level Detection ($\ge 15$ characters):** Pair across splits with character Levenshtein similarity $\ge 0.85$ OR word Jaccard similarity $\ge 0.80$ is classified as duplicate.
- **Document-level Detection:** Character 8-gram overlap between two documents $> 0.30$ is classified as identical template.
- **Action:** Cluster near-duplicates and force the entire cluster into the same split. If any cluster collides with Test or Holdout documents, **drop the entire cluster from the Train set**.
- **Reporting:** Report exact pair counts detected and resolved in Gate 1.

### Engine Selection & Harvesting Rules
- **Post-Gate 0 Engine Selection Criteria (R5):** Select **1 Primary Engine + 1 Comparative Engine** based on:
  1. High baseline accuracy on Thai text.
  2. Substantial yet recoverable error headroom (errors are primarily character/spelling/numeric confusions, not total layout collapse).
  3. Seamless execution on free-tier CPU / standard environment.
  4. Native line-level confidence output.
- **Engines Evaluated in Phase 0:**
  - `iapp/OpenThai2.0-OCR-Text` (CPU ONNX Runtime via `runtime/line_engine.py`, pinned commit hash v1.0.0).
  - `EasyOCR` (`th`, `en`, GPU T4, `detail=1` to retain bounding box coordinates).
  - `Tesseract 5` (`tha+eng`, CPU 4-core `ThreadPoolExecutor`): `--psm 3` default (fallback `--psm 11`) for full pages, `--psm 6`/`--psm 7` for cropped line snippets.
- **Line-Level Cache Export:** Export all OCR inferences to CSV with schema:
  `doc_id, line_idx, text, box, confidence, engine, model_version`
- **Data Schema (`train.jsonl` / `val.jsonl`):**
  Must include `"engine"`, `"model_version"`, `"confidence"` columns. Benchmark results must be reported both consolidated and broken down by engine.
- **Full-Page Line Alignment & Survivorship Bias (R6):**
  - Sort OCR bounding boxes by vertical Y-axis.
  - Monotonic Alignment (DTW / Monotonic DP) or Bipartite Matching with similarity floor ($\ge 0.55$) and length-diff cap ($\le 25\%$). Drop unmatched or multi-line merged pairs.
  - **Survivorship Bias Reporting (R6):** Must report line drop rate filtered out by alignment filter, broken down by domain and engine. Category A errors must be counted from raw lines before filtering. Acknowledge in Limitations that results do not cover severely broken lines dropped by alignment.
- **Timeout & Persistence Mitigation:**
  - Local `/kaggle/working` is ephemeral on timeout. Use `HF_TOKEN` to push `.jsonl`/`.parquet` shards every 50–100 images to a private Hugging Face Dataset repo.
  - Support resumable harvesting via `processed_doc_ids` and shardable index ranges (`start_idx`, `end_idx`).

### Volume, Clean Identity Fallback & Validation Set Rigor
- **Target Volume:**
  - **Minimum Viable:** `3,500 – 5,000` unique lines.
  - **Sweet Spot:** `5,000 – 10,000` unique lines.
  - *Fallback if volume is stuck at 1,500–2,500 lines:* Increase training to `5 – 6` epochs with strict Early Stopping on `Val CER` / `Val Loss`.
- **Validation Set Integrity (STABILITY REQUIREMENT - R8):**
  - Set Val split ratio to **15% – 20%** to guarantee **Val lines $\ge 500$ lines**.
  - Use **`StratifiedGroupKFold`** (stratified by domain, grouped by `doc_id`), ensuring **$\ge 80$ lines per domain** across all 4 domains.
  - If total harvested volume $< 3,400$ lines, report volume and increase Val ratio to ensure 500 lines.
- **Clean Identity Quota (25% – 30%) with Fallback:**
  - **NEVER** downsample/discard valid Real-OCR error pairs to hit the ratio.
  - Keep 100% of valid error pairs + natural clean pairs.
  - If natural clean pairs are $< 25\%$, sample authentic GT lines (from Train docs only) to create identical pairs `(gt, gt)` until the ratio reaches 25%–30% in the Train set.

---

## 4. Execution Phases & Quality Gates (Mapped to Stages 0–6)

### Stage 0: Sandbox Environment Calibration
- **Tasks:** Work on 3 dev docs and synthetic test cases. Verify metric scripts (`src/eval_metrics.py`), verify known-answer unit tests, record script SHA-256 hash.
- **Gate 0.0:** Unit tests pass 100% (56/56 suite pass), SHA-256 recorded (`368a01d1c53ad849570f2588d4f78e409cd7e0a157dbc9a5311500f42b3cee8a`), Git tag `plan-v2.2-locked` created.

### Stage 1: Engine Profiling & Baseline Calibration (Phase 0)
- **Tasks:**
  1. **Step 0.1 (Holdout Isolation - FIRST & BLIND):** Randomly sample strictly **10 documents (GT lines $\ge 300$)** with fixed seed from `ThaiOCRBench` across 4 domains. Quarantine and lock in `data/fresh_holdout_ids.json`.
  2. **Step 0.2 (Disjoint Sample Selection):** Select 30–50 sample pages from `ThaiOCRBench` that are strictly disjoint from the Fresh Holdout AND disjoint from the locked 20 In-Domain test docs.
  3. **Step 0.3 (Engine Setup & Benchmark):** Set up Kaggle CPU session with ONNX Runtime (`onnxruntime`, `pyclipper`, `opencv-python-headless`) for `iapp/OpenThai2.0-OCR-Text` (v1.0.0). Run comparative benchmark across EasyOCR, Tesseract 5, and OpenThai2.0 on the 30–50 disjoint pages. Cache outputs to CSV: `doc_id, line_idx, text, box, confidence, engine, model_version`.
  4. **Step 0.4 (Rigorous Error Profile Categorization - R10):**
     - Classify error profiles into 5 standard categories with explicit priority for overlapping spans:
       - **Category A: Unrecoverable Layout / Truncation** (Priority 1 - Highest when unrecoverable text loss $> 25\%$ length diff or severe crop/split is present).
       - **Category B: Numbers & Decimals** (Priority 2 - `o.o5 -> 0.05`, digits, currency; Rule-Solvable via Stage 1).
       - **Category C: Acronyms & Periods** (Priority 3 - `พ.ศ.`, abbreviations, dot spacing; Rule-Solvable via Stage 1).
       - **Category D: Diacritics & Vowels** (Priority 4 - Floating/misplaced tone marks, phinthu, all upper/lower vowels, sara e/ae; Neural-Demanding).
       - **Category E: Confusable Consonants** (Priority 5 - Visual/phonetic substitutions ข/ช, บ/ป, ด/ค in free text; Neural-Demanding).
     - **Reporting Standard:** Report both (1) *Mutually Exclusive (Dominant by Severity):* Category A > B > C > D > E, and (2) *Multi-label Frequency:* Raw occurrences of all categories. Stricter/lower proportion dictates Gate 0 decision.
  5. **Step 0.5 (Rule-Only Baseline Evaluation):** Evaluate on the locked 20 In-Domain docs:
     - **Config 0:** Stage 1 Only (Canonical Baseline)
     - **Config 1.5:** Stage 1 + Stage 1.5 Only (Deterministic Baseline, No Neural)
- **Gate 0 (Pass Criteria & Early Pivot Decision - R10):**
  - [ ] Complete comparative benchmark table (Raw CER, Latency, Error Breakdown) for all 3 engines.
  - [ ] **Early Pivot Evaluation (Measured on 20 In-Domain docs consolidated & by domain):**
    - *Case A (Definite Pivot):* If `iapp/OpenThai2.0-OCR-Text` achieves consolidated Raw CER $< 2.0\%$, halt ByT5 retraining and pivot project scope upfront to a lightweight "Normalizer + Guard" architecture.
    - *Case B (Gray Zone 2.0% – 3.0% — Neural Demand Threshold):*
      - Measure on **residual errors after Stage 1 + Stage 1.5**.
      - Denominator: **All residual errors (including Category A Layout)** *(Intentionally biases toward Early Pivot if layout is broken)*.
      - Numerator: **Neural-Demanding Residual Errors (Category D Diacritics/Vowels + Category E Consonants)**.
      - **Pre-registered Policy Decision:** If $\frac{\text{Category D} + \text{Category E}}{\text{All Residual Errors}} \ge 40\%$, proceed with ByT5 continual fine-tuning (substantial headroom exists). If $< 40\%$, **pivot upfront to Normalizer + Guard** (40% is an arbitrary pre-registered policy boundary). Stricter metric governs.
    - *Case C (Proceed with Fine-Tuning):* If Raw CER $> 3.0\%$, proceed to Phase 1.
  - [ ] Select 1 Primary Engine + 1 Comparative Engine according to R5.
  - [ ] Baselines for Config 0 and Config 1.5 recorded in Master Scorecard.
  - [ ] Fresh Holdout (10 docs, GT lines $\ge 300$) isolated with zero near-duplicate overlap to Train.

### Stage 2: Mini Harvest & Data Pipeline Verification
- **Tasks:** Harvest small batch (~10–15 docs, ~300–500 lines) using primary engine. Test Monotonic Alignment, measure alignment drop rate, verify near-duplicate logic, audit schema of `pepder`, record licenses in `DATA_LICENSES.md`.
- **Gate 2.0:** Audit $\ge 50$ alignment pairs with zero cross-line errors, drop rate reported by domain, licenses audited.

### Stage 3: Mini Train & Signal Verification
- **Tasks:** Fine-tune ByT5 on Stage 2 data with small Val set on Kaggle T4. Check fp32 stability, loss convergence, absence of NaN, verify Semantic Guard, check preliminary signal comparing Config A vs Config 1.5 on Val.
- **Gate 3.0:** Clean training completion, zero digit changes, Semantic Guard working properly. If Config A shows no signal over 1.5 on Val, pause to analyze root cause before scaling.

### Stage 4: Full Harvest & Full Training (Learning Curve)
- **Tasks:**
  1. Blacklist locked 20 In-Domain Test IDs and 10 Fresh Holdout IDs.
  2. Run resumable Dual-OCR harvesting (Primary + Comparative) with Y-axis Monotonic Alignment and remote sync (`HF_TOKEN`). Record `engine, model_version, confidence`.
  3. Apply near-duplicate clustering and de-biasing cross-splits.
  4. Apply `StratifiedGroupKFold` (15–20% Val split, ensuring $\ge 500$ lines and $\ge 80$ lines/domain in Val), fill Clean Identity quota (25–30%) on Train split, inspect P99 UTF-8 byte length, and export `train.jsonl` / `val.jsonl`.
  5. Train ByT5-small with fp32, gradient checkpointing, Dynamic Padding, evaluating learning curve at 25%, 50%, and 100% data.
- **Gate 4.0 (Gate 1 & Gate 2 Clearance):**
  - [ ] Zero `doc_id` and zero near-duplicate overlap across Train, Val, Test (20 docs), and Fresh Holdout (10 docs).
  - [ ] Clean Identity ratio is `25% – 30%` on Train without discarding real error pairs.
  - [ ] **Expanded Alignment Audit:** Manual/systematic inspection of **at least 100 random pairs** confirms zero toxic/cross-line alignment errors.
  - [ ] Val CER and Val Loss drop steadily. 10 fixed validation samples show no truncation or hallucination.

### Stage 5: True Final Benchmark Evaluation (Single Run)
- **Configuration Selection Protocol (CRITICAL - R8):**
  - Evaluate ablation matrix (Config 0, Config 1.5, Config A, Config B, Config C) and tune Router/Guard thresholds **strictly on the Validation Set ($\ge 500$ lines)**.
  - **Transparency on Stage 1.5 Bias (R8):** The 569-line set has known historical data snooping bias for Stage 1.5. Performance must be reported on BOTH the Validation Set (unbiased) and the 569-line In-Domain set (biased) to document this delta transparently.
  - The 569-line In-Domain test set is evaluated **only on the single winning configuration** to report official final performance. Backward tuning is strictly forbidden.
- **Gate 3 Criteria (Statistically Rigorous - R4, R9):**
  - **Hard Non-Negotiable Safety Gates (Must Pass Both Separately and Pooled):**
    - `Overcorrection Rate (OR) <= 1.5%` on 569 lines (observed value + 95% Wilson Score Interval).
    - `Effective DPR >= 99.8%` on 569 lines (observed value + 95% Wilson Score Interval).
    - `Pooled OR <= 1.5%` across combined (569 lines + Fresh Holdout).
    - *Fresh Holdout Safety Protocol (Pre-registered RCA - R9):*
      - Fresh Holdout independently reported with 95% Wilson Interval.
      - **Hard Failure ($n_{\text{err}} \ge 2$):** If Holdout has $\ge 2$ mutated clean lines, it FAILS immediately. No RCA permitted.
      - **Single-Error Case ($n_{\text{err}} = 1$):** Triggers mandatory **Pre-registered Root-Cause Analysis (RCA)**:
        - If confirmed as Ground Truth annotation flaw: fix the GT label, recompute OR, and report both before/after (must fix GT identically across all configs and baseline).
        - If confirmed as true model mutation/hallucination: counts as a strict **FAIL** (no automatic waiver).
      - Any mutation causing financial/numerical shift is a strict FAIL.
  - **Primary Performance Gate (CER Reduction - Option 2):**
    - Evaluated via Document-level Cluster Bootstrap (10,000 resamples, fixed seed, relative reduction calculated from sum of edits / sum of reference chars per resample, reporting 2.5th to 97.5th percentiles).
    - **Pass Criteria:** Point estimate (mean) $\ge +10.0\%$ **AND** lower bound of 95% Bootstrap CI $> 0.0\%$.
    - *Status "Inconclusive":* If mean $\ge +10.0\%$ but 95% CI lower bound $\le 0.0\%$, classify as "Inconclusive / Unclear" and trigger remediation protocol.
    - *Fresh Holdout Confirmation:* Point estimate on Fresh Holdout must be positive ($> 0.0\%$). Report observed reduction and 95% CI.
  - **Proof of ByT5 Utility (R4):**
    - Paired document-level bootstrap (10,000 resamples) between Config A and Config 1.5 must yield 95% CI lower bound of $(A - 1.5) > 0.0\%$.
    - Report Config 1.5 vs Config 0 to isolate Stage 1.5 contribution.
    - If not met: reposition as Normalizer + Guard according to fallback.
  - **Operational Metric:**
    - `Guard Revert Rate <= 25%` (strictly subordinate to OR and DPR).
- **Remediation & Fallback Protocol:**
  - If CER reduction $< +10\%$ or CI lower bound $\le 0.0\%$ (while safety gates pass): allow **maximum 2 retry iterations**:
    - *Iteration 1:* Expand training volume / inject OCR confidence as input / narrow Router threshold on Validation set.
    - *Iteration 2:* Switch from sequence generation to span-level correction.
    - *If still $< +10\%$:* Reposition project as "Canonical Normalizer + Semantic Guard" with ByT5 as an optional plugin; report authentic numbers honestly.
  - If OR $> 1.5\%$ or DPR $< 99.8\%$: Hard rejection. Roll back ByT5 to rule-based only or tighten Guard.

### Stage 6: Post-Release Extensions (Optional)
- Convert final model to ONNX + INT8 Dynamic Quantization (`optimum`), benchmark CPU latency $\le 300\text{ ms/line}$. Test zero-shot on second engine, evaluate on downstream document AI.

---

## 5. Acceptance Criteria Summary (Master KPIs)
| Metric | Role | Baseline (Raw EasyOCR) | Minimum Pass (Release v1.0) | Stretch Goal | Evaluation Rigor | Hard / Soft |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Overcorrection Rate (OR)** | Safety | — | **`<= 1.5%`** | `<= 1.0%` | Observed + 95% Wilson Interval | **HARD (Non-negotiable)** |
| **Effective DPR (Numeric Safety)** | Safety | — | **`>= 99.8%`** | `100.0%` | Observed + 95% Wilson Interval | **HARD (Non-negotiable)** |
| **Pooled OR (Combined)** | Safety | — | **`<= 1.5%`** | `<= 1.0%` | 569 lines + Fresh Holdout | **HARD (Non-negotiable)** |
| **Relative CER Reduction** | Performance | `0.00%` (Raw `6.19%`) | **`>= +10%` to `+15%`** | `>= +20%` | Mean $\ge 10\%$ & 95% CI Lower Bound $> 0$ | Soft (2 Retries -> Fallback) |
| **ByT5 Utility (Config A vs 1.5)** | Rigor (R4) | — | **Paired CI Lower Bound $> 0$** | Lower Bound $\ge +5\%$ | Paired 10k Bootstrap (A - 1.5) | **HARD for ByT5 Claim** |
| **Fresh Holdout Validation** | Confirmation | — | **Reduction $> 0.0\%$** | $\ge +10.0\%$ | 10 docs (GT $\ge 300$); OR $\le 1.5\%$ (1-err RCA) | **HARD on Safety** |
| **Guard Revert Rate** | Operational | — | **`<= 25%`** | `<= 15%` | Subordinate to OR/DPR | Soft |
| **CPU Latency** | Operational | — | **`<= 300 ms/line`** | `<= 150 ms` (ONNX) | Standard CPU | Soft |
| **Thai WER (`newmm`)** | Secondary | `0.00%` | **Report delta** | — | PyThaiNLP newmm | Supporting |
