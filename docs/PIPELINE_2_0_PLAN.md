# DuckerOCR-Restore-Thai: Pipeline 2.0 Master Plan & Execution Roadmap

> **การกำกับดูแลทางวิศวกรรม (Governance):** แผนปฏิบัติการฉบับนี้ต้องปฏิบัติตามกฎเหล็กใน [CORE_RULES.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/CORE_RULES.md) (R1–R11 และ Stages 0–6) อย่างเคร่งครัด โดยมีบันทึกปัญหาใน [ISSUES.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/ISSUES.md) และการตรวจสอบสิทธิ์ใน [DATA_LICENSES.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/DATA_LICENSES.md)

---

## 1. ภาพรวมสถาปัตยกรรม (Pipeline 2.0 Architecture)

```
[Raw OCR Input: iapp/OpenThai2.0 / EasyOCR / Tesseract]
                         │
                         ▼
  ┌──────────────────────────────────────────────┐
  │ Stage 1: Canonical Normalizer               │  <-- Unicode NFC, สระลอย/จม, เเ->แ, เลขทศนิยม (o.o5 -> 0.05)
  └──────────────────────┬───────────────────────┘      *(ใช้กับ OCR Input เท่านั้น ห้ามแตะต้อง Ground Truth)*
                         │
                         ▼
  ┌──────────────────────────────────────────────┐
  │ Stage 1.5: Contextual Confusion Matrix       │  <-- แช่แข็งเด็ดขาด (ห้ามเติมกฎจาก Test Set)
  └──────────────────────┬───────────────────────┘      *(มี In-Domain Bias บนชุด 569 บรรทัด; ตัดสินปลดระวางบน Val Set)*
                         │
                         ▼
  ┌──────────────────────────────────────────────┐
  │ Bypass Router (Risk Proxy Engine)            │  <-- คำนวณคะแนนความเสี่ยง & โครงสร้างตัวอักษร
  └──────┬────────────────────────────────┬──────┘
         │ (ZONE 1: สะอาด / ตัวเลขล้วน)     │ (ZONE 2 & 3: ข้อความเสี่ยง / เพี้ยน)
         ▼                                ▼
  [100% Identity Bypass]   ┌──────────────────────────────────────────────┐
         │                 │ Stage 2: Continual Fine-tuned ByT5-small     │  <-- โมเดล 300M (เทรนบน Real Data)
         │                 └──────────────────────┬───────────────────────┘
         │                                        │
         │                                        ▼
         │                 ┌──────────────────────────────────────────────┐
         │                 │ Stage 3: Semantic & Numeric Guardrails       │  <-- เกณฑ์แข็ง: OR <= 1.5%, DPR >= 99.8%
         │                 └──────────────────────┬───────────────────────┘      *(ห้ามผ่อน Guard เพื่อเอาใจ Revert Rate)*
         │                                        │
         ▼                                        ▼
  [ ผลลัพธ์สมบูรณ์ ] <────────────────────────────┘ (ตรวจผ่าน -> คืนค่า / ตกเกณฑ์ -> Revert กลับ)
```

---

## 2. แผนผังลำดับงานและเกณฑ์การผ่าน (Stages 0–6 Interactive Flowchart)

```mermaid
flowchart TD
    subgraph S0["Stage 0: Sandbox Environment Calibration"]
        T0["Verify Metrics Unit Tests in eval_metrics.py"] --> T1["Record SHA-256 Checksum of Metric Script"]
        T1 --> T2["Git Tag: plan-v2.2-locked (R1 Pre-registration)"]
    end

    subgraph S1["Stage 1: Engine Profiling & Calibration (Phase 0)"]
        Z0["Step 0.1: Sample Fresh Holdout Strictly (10 docs, GT Lines >= 300, Fixed Seed)"] --> Z1["Step 0.2-0.3: Benchmark Engines on Disjoint Pages (30-50 pages)"]
        Z1 --> Z2["Measure Raw CER, Latency & Error Profile (Category A-E) with Line Confidence"]
        Z2 --> Z3{"Early Pivot Check on 20 Docs"}
        Z3 -->|"Raw CER < 2.0% (or Gray Zone 2-3% Residual Cat D+E < 40%)"| Z_PIVOT["Early Pivot: Normalizer + Guard Only (Skip ByT5)"]
        Z3 -->|"Raw CER > 3.0% (or Gray Zone Residual Cat D+E >= 40%)"| Z4["Select Primary + Comparative Engine (R5) & Lock Baselines"]
    end

    subgraph S2["Stage 2: Mini Harvest & Pipeline Verification"]
        M1["Harvest Small Batch (~10-15 docs, ~300-500 lines) with Primary Engine"] --> M2["Audit >= 50 Pairs for Zero Cross-Line Alignment"]
        M2 --> M3["Verify pepder Schema & Record Licenses in DATA_LICENSES.md"]
    end

    subgraph S3["Stage 3: Mini Train & Signal Verification"]
        N1["Mini Fine-Tune ByT5 on T4 (fp32)"] --> N2["Check Zero Loss NaN, Zero Truncation & Zero Digit Changes"]
        N2 --> N3{"Signal Check on Val Set: Config A shows headroom over 1.5?"}
        N3 -->|No Signal| N_PAUSE["Pause & Root Cause Analysis before Scaling"]
        N3 -->|Signal Valid| N4["Proceed to Stage 4"]
    end

    subgraph S4["Stage 4: Full Harvest & Full Training (Learning Curve)"]
        A1["Dual-OCR Harvesting (1 Primary + 1 Comparative) Excl. 20 Test & 10 Holdout"] --> A2["Near-Duplicate De-biasing (Lev >= 0.85, 8-gram > 0.30)"]
        A2 --> A3["StratifiedGroupKFold (Val 15-20%, >= 500 lines, >= 80/domain)"]
        A3 --> A4["Inject 25-30% Clean Identity (Train only)"]
        A4 --> A5["Train ByT5 Learning Curve at 25%, 50%, 100% Data"]
    end

    subgraph S5["Stage 5: True Evaluation (Single Run)"]
        C1["Ablation & Tuning on Val Set ONLY (>= 500 lines): Config 0 vs 1.5 vs A vs B vs C"] --> C2["Select Winning Configuration from Unbiased Val Results"]
        C2 --> C3["Run Winning Config on Locked 20 In-Domain Docs (569 lines)"]
        C3 --> C4{"Gate 3: OR <= 1.5%, DPR >= 99.8%, Mean CER Red. >= 10% & CI Lower > 0?"}
        C4 -->|Failed Safety / Inconclusive| C_FALLBACK["Remediation (Max 2 Rounds) -> Fallback: Normalizer+Guard"]
        C4 -->|Passed All Criteria| C5["Single Confirmation Run on Fresh Holdout (10 docs, GT >= 300)"]
        C5 --> C6{"Holdout Safety: Separate OR <= 1.5% (Pre-registered RCA) & Pooled OR <= 1.5% & DPR >= 99.8%?"}
        C6 -->|Passed| C7{"Proof of ByT5 Utility (R4): Paired Bootstrap 95% CI (A - 1.5) > 0?"}
        C7 -->|Passed| C8["Run OOD Test (openthaigpt) + Report 10k-resample 95% Bootstrap CI"]
    end

    subgraph S6["Stage 6: Post-Release Extensions (Optional)"]
        D1["Convert Best Model to ONNX INT8 (optimum)"] --> D2["Benchmark PyTorch vs ONNX Latency (<= 300ms)"]
        D2 --> D3["Public Model Card + Derived Dataset + GitHub v1.0"]
    end

    S0 -->|"Gate 0.0: Hash Logged & Tagged"| S1
    S1 -->|"Gate 1.0: Engines Selected & Holdout Locked"| S2
    S2 -->|"Gate 2.0: 0% Cross-line & Licenses Audited"| S3
    S3 -->|"Gate 3.0: Train Stable & Signal Confirmed"| S4
    S4 -->|"Gate 4.0: Learning Curve & Full Dataset Valid"| S5
    S5 -->|"Gate 5.0: Hard Safety Met & R4 Proven"| S6
```

---

## 3. รายละเอียดการปฏิบัติงานแบ่งตามสเตจ (Checklist Stages 0–6)

### Stage 0: Sandbox Environment Calibration
* **งานที่ต้องทำ:**
  - [x] ทดสอบความถูกต้องของสคริปต์ประเมินผล `src/eval_metrics.py` ด้วย Known-Answer Unit Tests (ผ่าน 12/12 และชุดทดสอบรวม 56/56 ผ่าน 100%)
  - [x] บันทึกค่า **SHA-256 Checksum** ของสคริปต์ลงในรายงาน: `368a01d1c53ad849570f2588d4f78e409cd7e0a157dbc9a5311500f42b3cee8a`
  - [x] ตรวจสอบว่านโยบาย Ground Truth Normalization (R3: NFC + Basic Whitespace + Strip Control Chars) ถูกบังคับใช้อย่างเคร่งครัด
  - [x] ดำเนินการสร้าง Git Tag: `git tag plan-v2.2-locked`

---

### Stage 1: Engine Profiling & Calibration (Phase 0)
* **สภาพแวดล้อม:** Kaggle CPU Session (เปิด Internet)
* **โมเดลที่ทดสอบ:** `iapp/OpenThai2.0-OCR-Text` (ONNX Runtime, commit hash v1.0.0), `EasyOCR`, และ `Tesseract 5`
* **งานที่ต้องทำ:**
  - [ ] **Step 0.1 (Holdout Isolation - FIRST & 100% BLIND):** สุ่มล็อกเอกสาร **Fresh Holdout จำนวน 10 ฉบับ** (กระจาย 4 โดเมน โดเมนละ 2–3 ฉบับ โดยมีจำนวนบรรทัด Ground Truth รวม $\ge 300$ บรรทัด) ด้วย Fixed Seed ก่อนเห็นผล OCR และบันทึก ID ขังไว้ใน `data/fresh_holdout_ids.json`
  - [ ] **Step 0.2 (Disjoint Sample Selection):** คัดเลือกหน้าตัวอย่าง 30–50 หน้าจาก ThaiOCRBench โดยต้อง **ไม่ทับซ้อนกับ Fresh Holdout 10 ฉบับ และไม่ทับซ้อนกับ 20 เอกสารทดสอบเดิมเด็ดขาด**
  - [ ] **Step 0.3 (Engine Setup & Benchmark):** ติดตั้ง `onnxruntime`, `pyclipper`, `opencv-python-headless` และรันเปรียบเทียบ 3 Engines บน 30–50 หน้าที่แยกไว้ บันทึกผลเป็น CSV Cache: `doc_id, line_idx, text, box, confidence, engine, model_version`
  - [ ] **Step 0.4 (Rigorous Error Profile Categorization - R10):** จำแนก Error Profile ออกเป็น 5 หมวดมาตรฐาน:
    - **Category A: Unrecoverable Layout / Truncation** (Priority 1 - สูงสุดเมื่อข้อความขาดหาย $> 25\%$ length diff หรือภาพถูกตัดแหว่ง)
    - **Category B: Numbers & Decimals** (Priority 2 - `o.o5 -> 0.05`, ตัวเลขเงิน, วันที่; Rule-Solvable ด้วย Stage 1)
    - **Category C: Acronyms & Periods** (Priority 3 - `พ.ศ.`, ตัวย่อ, การเว้นวรรครอบจุด; Rule-Solvable ด้วย Stage 1)
    - **Category D: Diacritics & Vowels** (Priority 4 - วรรณยุกต์และสระทั้งหมด: สระลอย/จม, วรรณยุกต์ซ้อน, พินทุ, เ+เ; Neural-Demanding)
    - **Category E: Confusable Consonants** (Priority 5 - ตัวสะกด/พยัญชนะคล้ายกันตามบริบท ข/ช, บ/ป, ด/ค; Neural-Demanding)
    - **เกณฑ์การรายงาน:** รายงานทั้งแบบ (1) *Mutually Exclusive (Dominant by Severity):* Category A > B > C > D > E และ (2) *Multi-label Frequency:* นับความถี่จริงทุกประเภท โดยใช้ค่าที่เข้มงวดกว่า (สัดส่วน D+E ต่ำกว่า) ในการตัดสินใจ
  - [ ] **Step 0.5 (Rule-Only Baseline Assessment):** ประเมินตัวเลข Baseline บน 20 เอกสารเดิม:
    - **Config 0:** Stage 1 Canonical Normalization Only
    - **Config 1.5:** Stage 1 + Stage 1.5 Confusion Matrix Only (ไม่มี ByT5)
* **Gate 1.0 เกณฑ์การผ่าน & Early Pivot:**
  - [ ] มีตารางเปรียบเทียบ Raw CER, Latency และ Error Profile ของ 3 Engines
  - [ ] **Early Pivot Evaluation (วัดบน 20 เอกสารเดิม Consolidated และรายงานแยกราย 4 โดเมน):**
    - *กรณี Raw CER $< 2.0\%$:* ยุติการเทรน ByT5 ทันที และปรับขอบเขตโปรเจกต์เป็น "Normalizer + Guard"
    - *กรณีช่วงเทา (Raw CER 2.0% – 3.0% — เกณฑ์ความคุ้มค่า ByT5):*
      - คำนวณบน **Residual Errors หลังผ่าน Stage 1 + 1.5**
      - ตัวหาร: **Residual Errors ทั้งหมด (รวม Category A Layout)** *(ระบุเป็นนโยบายล่วงหน้าว่าการรวม A มีเจตนาให้ระบบเอนเอียงไปทาง Early Pivot หากภาพมีโครงสร้างพัง)*
      - ตัวตั้ง: **Neural-Demanding Residual Errors (Category D วรรณยุกต์/สระ + Category E พยัญชนะ)**
      - **เกณฑ์นโยบายที่ลงทะเบียนล่วงหน้า (Pre-registered Policy):** หาก $\frac{\text{Category D} + \text{Category E}}{\text{Residual Errors ทั้งหมด}} \ge 40\%$ ให้เดินหน้าเทรน ByT5 ต่อเนื่อง; หาก $< 40\%$ ให้ **ยุติการเทรน ByT5 และ Pivot ทันที** (ตัวเลข 40% เป็นเกณฑ์นโยบายล่วงหน้าเพื่อป้องกันการเทรนโมเดล 300M โดยไม่คุ้มค่า)
    - *กรณี Raw CER $> 3.0\%$:* เดินหน้าสู่ Stage 2 ตามแผน
  - [ ] คัดเลือก **Engine หลัก 1 ตัว + Engine เปรียบเทียบ 1 ตัว** ตามเกณฑ์ R5
  - [ ] บันทึกตัวเลข Baseline ของ Config 0 และ Config 1.5 ลง Master Scorecard
  - [ ] แยกขัง Fresh Holdout (10 เอกสาร, GT รวม $\ge 300$ บรรทัด) โดยไม่มีการเปิดดูเนื้อหาหรือรั่วไหลไปชุดเทรน

---

### Stage 2: Mini Harvest & Pipeline Verification
* **งานที่ต้องทำ:**
  - [ ] สกัดข้อมูลชุดเล็ก (~10–15 เอกสาร, ~300–500 บรรทัด) ด้วย Engine หลักตัวเดียว
  - [ ] ตรวจสอบความถูกต้องของอัลกอริทึม Monotonic Line Alignment
  - [ ] ตรวจสอบ Schema จริงของ `pepder` ใน `metadata.csv` (รวมถึงคอลัมน์ `category`)
  - [ ] ตรวจสอบ License และบันทึกลงใน `DATA_LICENSES.md` (R7)
* **Gate 2.0 เกณฑ์การผ่าน:**
  - [ ] สุ่มตรวจคู่ Alignment อย่างน้อย 50 คู่ พบข้อผิดพลาดข้ามบรรทัดเป็น 0%
  - [ ] รายงาน Drop Rate ของฟิลเตอร์แยกตามโดเมนและ Engine (R6)
  - [ ] บันทึกสถานะ License ลงใน `DATA_LICENSES.md` ครบถ้วน

---

### Stage 3: Mini Train & Signal Verification
* **งานที่ต้องทำ:**
  - [ ] รันการเทรน ByT5-small รอบสั้นๆ บน Kaggle T4 (fp32 Only, gradient checkpointing) ด้วยข้อมูล Stage 2
  - [ ] ตรวจสอบการคอนเวอร์จของ Loss ป้องกันปัญหา Loss NaN และการตัดคำขาด
  - [ ] ตรวจสอบพฤติกรรมของ Semantic Guard ป้องกันการเปลี่ยนแปลงตัวเลข
  - [ ] ตรวจสอบสัญญาณเปรียบเทียบเบื้องต้นระหว่าง Config A เทียบกับ Config 1.5 บน Validation Set
* **Gate 3.0 เกณฑ์การผ่าน:**
  - [ ] การเทรนจบลงอย่างสมบูรณ์โดยไม่เกิดแครชหรือ Loss NaN
  - [ ] Guard สกัดกั้นการเปลี่ยนแปลงตัวเลขได้ 100% (Zero Digit Change)
  - [ ] *Signal Check:* หาก Config A ไม่แสดงสัญญาณที่ดีกว่า Config 1.5 บน Validation Set ให้หยุดวิเคราะห์หาสาเหตุก่อนขยายขนาดข้อมูล (บันทึกลงใน `ISSUES.md`)

---

### Stage 4: Full Harvest & Full Training (Learning Curve)
* **งานที่ต้องทำ:**
  - [ ] Blacklist 20 เอกสารเดิม และ 10 เอกสาร Fresh Holdout ออกจากชุดเทรนเด็ดขาด
  - [ ] รัน Dual-OCR (Engine หลัก + ตัวเปรียบเทียบ) พร้อมจัดแนวบรรทัด Monotonic Y-Axis Alignment
  - [ ] บันทึกคอลัมน์ `"engine"`, `"model_version"`, `"confidence"` ในข้อมูลทุกแถว
  - [ ] ตรวจจับ Near-Duplicate (บรรทัด Lev $\ge 0.85$ หรือ Jaccard $\ge 0.80$; เอกสาร 8-gram $> 0.30$) รวมเป็น Cluster หากชน Test/Holdout ให้ตัดออกจากชุดเทรนทันที
  - [ ] แบ่งชุด Train/Val ด้วย **`StratifiedGroupKFold`** (Val 15%–20%) คุมให้มี **$\ge 500$ บรรทัด** และมี **$\ge 80$ บรรทัดต่อโดเมน** ครบ 4 โดเมน
  - [ ] เติม Clean Identity Quota ให้แตะ 25%–30% ในชุด Train (สุ่มจาก GT แท้ ห้ามทิ้ง Error Pair)
  - [ ] เทรน ByT5-small พร้อมวัด Learning Curve ที่สัดส่วนข้อมูล 25%, 50%, และ 100%
* **Gate 4.0 เกณฑ์การผ่าน:**
  - [ ] ได้ข้อมูล 3,500 – 5,000 บรรทัดขึ้นไป (Val set $\ge 500$ บรรทัด, $\ge 80$ ต่อโดเมน)
  - [ ] Overlap ของ `doc_id` และ Near-duplicate ข้าม Split เท่ากับ 0
  - [ ] **Expanded Alignment Audit:** ตรวจสอบความถูกต้องของคู่ข้อความอย่างน้อย **100 คู่ตัวอย่าง** พบข้อผิดพลาดข้ามบรรทัดเป็น 0%
  - [ ] Val CER และ Loss ลดลงสม่ำเสมอ ตรวจ 10 ตัวอย่างต่อรอบไม่พบการตัดคำขาดหรือหลอนคำ

---

### Stage 5: True Evaluation (Single Run)
* **กฎเหล็กการเลือก Config บน Validation Set (R8):**
  - ประเมินและคัดเลือก Config (Config 0, Config 1.5, Config A, Config B, Config C) รวมถึงจูนค่า Router/Guard บน **Validation Set ($\ge 500$ บรรทัด) เท่านั้น**
  - **ความโปร่งใสเรื่อง Stage 1.5 In-Domain Bias:** ชุด 20 เอกสารเดิมมีความเอนเอียง (Data Snooping Bias) ดังนั้นในรายงานต้องแสดงผล Config 1.5 บนทั้ง Val Set (ไม่เอนเอียง) และชุด 569 บรรทัด (เอนเอียง) พร้อมระบุเหตุผลอย่างตรงไปตรงมา
  - ชุด 20 เอกสารเดิม (569 บรรทัด) ใช้สำหรับ **รายงานผลไฟนอลของ Config ที่ถูกเลือกแล้วเท่านั้น** ห้ามนำผลการทดสอบบนชุดนี้ไปปรับจูนย้อนกลับเด็ดขาด
* **ลำดับการประเมินผลอย่างเป็นทางการ:**
  $$\text{ชุด In-Domain (569 บรรทัด)} \longrightarrow \text{ชุด Fresh Holdout (10 เอกสาร)} \longrightarrow \text{ชุด OOD (openthaigpt)}$$
* **Gate 5.0 เกณฑ์การผ่าน (Gate 3 Master Criteria):**
  - **เกณฑ์ความปลอดภัยแข็ง (Hard Non-Negotiable - ต้องผ่านทั้งแบบแยกและแบบรวม):**
    - `Overcorrection Rate (OR) <= 1.5%` บนชุด 569 บรรทัด (ตัดสินจากค่าจริง พร้อมรายงาน 95% Wilson Score Interval)
    - `Effective DPR >= 99.8%` บนชุด 569 บรรทัด (ตัดสินจากค่าจริง พร้อมรายงาน 95% Wilson Score Interval)
    - `Pooled OR <= 1.5%` รวมกันระหว่างชุด 569 บรรทัด + Fresh Holdout
    - *Fresh Holdout Safety Protocol (Pre-registered RCA - R9):*
      - รายงาน OR ของ Fresh Holdout แยกต่างหากพร้อม 95% Wilson Interval
      - **กรณี $n_{\text{err}} \ge 2$:** หาก Holdout มีบรรทัดคลีนที่แก้ผิดตั้งแต่ 2 บรรทัดขึ้นไป **ถือว่าตกเกณฑ์ทันที (FAIL)** ไม่มีการไต่สวน RCA
      - **กรณี $n_{\text{err}} = 1$:** เปิดการไต่สวน RCA ที่ลงทะเบียนไว้ล่วงหน้า:
        - หากตรวจพบว่าเป็นความผิดพลาดของ Ground Truth (GT Typo): แก้ไข GT ให้ถูกต้อง คำนวณ OR ใหม่ และรายงานตัวเลขทั้งก่อน/หลัง (ต้องแก้ GT เดียวกันให้ทุก Config ย้อนหลัง)
        - หากตรวจพบว่าเป็นความผิดพลาดของโมเดลจริง (Model Hallucination): **นับเป็นตกเกณฑ์ทันที (FAIL)** ไม่มีการยกเว้น
      - การแก้ไขข้อความใดๆ ที่ทำให้ตัวเลขเปลี่ยน ถือเป็น FAIL ทันที
  - **เกณฑ์ประสิทธิภาพหลัก (CER Reduction - Option 2):**
    - ประเมินด้วย Document-level Cluster Bootstrap (10,000 รอบ, Fixed Seed, คำนวณ Relative Reduction จากผลรวม Error ต่อรอบ, รายงาน Percentile 2.5–97.5)
    - **เกณฑ์ผ่าน:** ค่ากลาง (Mean Point Estimate) $\ge +10.0\%$ **และ** ขอบล่างของ 95% Bootstrap CI ต้องมากกว่าศูนย์ ($> 0.0\%$)
    - *สถานะ "ผลยังไม่ชัด":* หากค่ากลาง $\ge +10.0\%$ แต่ขอบล่าง $\le 0.0\%$ ให้จัดเป็นสถานะผลยังไม่ชัดเจน และเข้าสู่แผนสำรอง
    - *การยืนยันบน Fresh Holdout:* รันเพียง **ครั้งเดียว** หลังผ่านชุด 569 บรรทัด โดยค่า Relative Reduction ต้องไม่ติดลบ ($> 0.0\%$) รายงานค่าจริงและ 95% CI
  - **การพิสูจน์คุณค่า ByT5 (Proof of ByT5 Utility - R4):**
    - Paired Document-level Cluster Bootstrap (10,000 รอบ) ระหว่าง **Config A เทียบ Config 1.5** ต้องได้ขอบล่าง 95% CI ของความต่างสัมพัทธ์ $(A - 1.5) > 0.0\%$
    - หากขอบล่าง $\le 0.0\%$: ให้ปรับตำแหน่งโปรเจกต์เป็น "Normalizer + Guard" ตามแผนสำรองทันที
  - **เกณฑ์ปฏิบัติการ:** `Guard Revert Rate <= 25%` (เป็นรอง OR และ DPR เสมอ)

---

### Stage 6: Post-Release Extensions (Optional)
- [ ] แปลงโมเดลที่ชนะเป็น **ONNX + INT8 Dynamic Quantization** ด้วย `optimum`
- [ ] วัดความเร็ว Latency ให้ต่ำกว่า **300 ms/บรรทัด** บน CPU
- [ ] ทดสอบ Zero-Shot บน Engine ที่สอง และทดสอบการทำงานร่วมกับระบบ Downstream Document AI

---

## 4. แถบเครื่องมือตรวจสอบด่วน (CLI Cheat Sheet)

```bash
# 1. ทดสอบ Baseline Config 0 (Stage 1 Only):
python pipeline.py --raw "เเละ o.o5 บาท" --gt "และ 0.05 บาท" --no-stage1-5 --no-neural

# 2. ทดสอบ Baseline Config 1.5 (Rule-based Only, ไม่มี ByT5):
python pipeline.py --raw "เเละ o.o5 บาท" --gt "และ 0.05 บาท" --no-neural

# 3. ทดสอบ Full Pipeline (Config A):
python pipeline.py --raw "เเละ o.o5 บาท" --gt "และ 0.05 บาท"

# 4. ทดสอบ Config B (ปลดระวาง Stage 1.5):
python pipeline.py --raw "เเละ o.o5 บาท" --gt "และ 0.05 บาท" --no-stage1-5

# 5. รันชุดทดสอบ Unit Tests ทั้งหมด (51 ข้อ):
pytest -q tests/
```

---

## 5. ตารางบันทึกผลการทดลองจริง (Benchmark & Evaluation Scorecard)

### 5.1 ตารางเปรียบเทียบ OCR Engine ใน Phase 0 (Engine Benchmark Scorecard)
*ทดสอบบนตัวอย่างเอกสาร 30–50 หน้าที่ไม่ทับซ้อนกับ Holdout และ 20 เอกสารเดิม*

| Engine | Hardware | Raw CER (%) | Latency (s/page) | P99 Line Yield | Error Profile: Category A-E (Dominant / Multi-label) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **iapp/OpenThai2.0-OCR-Text** | CPU ONNX | `[ ผล ]` | `[ วินาที ]` | `[ บรรทัด ]` | `[ Layout % / Num % / Acronym % / Diacritic % / Consonant % ]` |
| **EasyOCR** | GPU T4 | `[ ผล ]` | `[ วินาที ]` | `[ บรรทัด ]` | `[ Layout % / Num % / Acronym % / Diacritic % / Consonant % ]` |
| **Tesseract 5 (tha)** | CPU 4-core | `[ ผล ]` | `[ วินาที ]` | `[ บรรทัด ]` | `[ Layout % / Num % / Acronym % / Diacritic % / Consonant % ]` |

---

### 5.2 ตารางสรุปตัวชี้วัดหลักระดับองค์รวม (Master KPI Scorecard)
*ทดสอบบนชุด In-Domain Test Set (20 เอกสารจริง / 569 บรรทัด)*

| ตัวชี้วัด (Metric) | บทบาท | ประเภทเกณฑ์ | Baseline (Raw EasyOCR) | v1.0 ผลจริงเดิม | v2.0 เป้าหมาย | v2.0 ผลที่ทำได้จริง (Actual) | สถานะ (Status) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Overcorrection Rate (OR)** | Safety | **HARD** | — | `2.01%` (5 บรรทัด) | **`<= 1.5%`** | `[ ค่าจริง + 95% Wilson ]` | `[ PENDING ]` |
| **Effective DPR (Numeric Safety)** | Safety | **HARD** | — | `99.13%` | **`>= 99.8%`** | `[ ค่าจริง + 95% Wilson ]` | `[ PENDING ]` |
| **Pooled OR (Combined)** | Safety | **HARD** | — | — | **`<= 1.5%`** | `[ 569 lines + Fresh Holdout ]` | `[ PENDING ]` |
| **Relative CER Reduction (%)** | Performance | Soft | `0.00%` | `+2.33%` | **`Mean >= +10% & CI Lower > 0`** | `[ Mean (2.5%-97.5% CI) ]` | `[ PENDING ]` |
| **ByT5 Utility: Paired (A vs 1.5)** | Rigor (R4) | **HARD** | — | — | **Paired 95% CI Lower Bound $> 0$** | `[ Paired Bootstrap CI ]` | `[ PENDING ]` |
| **Fresh Holdout Validation** | Confirmation | **HARD (Safety)** | — | — | **Red. $> 0\%$, Separate OR $\le 1.5\%$ (1-err RCA)** | `[ ผล Holdout + 95% Wilson ]` | `[ PENDING ]` |
| **Guard Revert Rate (%)** | Operational | Soft | — | `58.9%` (86 บรรทัด) | **`<= 25.0%`** | `[ ค่าจริง ]` | `[ PENDING ]` |
| **CPU Latency (ms/line)** | Operational | Soft | — | `238.6 ms` | **`<= 300 ms`** | `[ ค่าจริง ]` | `[ PENDING ]` |

---

### 5.3 ตารางเปรียบเทียบ Ablation Sweep ใน Stage 5 (ประเมินบน Validation Set $\ge 500$ บรรทัด)

| การตั้งค่า (Configuration) | องค์ประกอบสถาปัตยกรรม | Val CER (%) | Val Relative Red. (%) | Val OR (%) | Val DPR (%) | Val Revert Rate (%) | คำตัดสิน (Decision) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Config 0** | Stage 1 Only (Canonical) | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `0.0%` | Baseline ต่ำสุด |
| **Config 1.5** | Stage 1 + Stage 1.5 Only (No ByT5) | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `0.0%` | วัดมูลค่าของ Rule-based (Unbiased) |
| **Config A** | Stage 1 + 1.5 + Router + ByT5 v2 + Guard | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | Full Pipeline |
| **Config B** | Stage 1 + Router + ByT5 v2 + Guard | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | ปลดระวาง Stage 1.5 |
| **Config C** | Relaxed Router Thresholds | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | `[ ผล ]` | ขยายการเรียก ByT5 |

---

### 5.4 ตารางผลการทดสอบบนชุด Fresh Holdout (10 เอกสาร, GT รวม $\ge 300$)
*รันเพียงครั้งเดียวเมื่อจบ Stage 5*

| หมวดหมู่เอกสาร | Document ID | จำนวนบรรทัด GT | บรรทัดคลีน ($n_{\text{clean}}$) | Raw CER (%) | Restored CER (%) | Relative Red. (%) | DPR (%) | OR (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Government** | `[ ID ]` | `[ บรรทัด ]` | `[ คลีน ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` |
| **Finance** | `[ ID ]` | `[ บรรทัด ]` | `[ คลีน ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` |
| **Academic** | `[ ID ]` | `[ บรรทัด ]` | `[ คลีน ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` |
| **Receipt** | `[ ID ]` | `[ บรรทัด ]` | `[ คลีน ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` |
| **รวมทั้งหมด** | **10 เอกสาร** | `[ >= 300 ]` | `[ คลีนรวม ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % ]` | `[ % (Wilson CI, RCA if n_err=1) ]` |

---

### 5.5 ตารางรายงานความเอนเอียงจากการคัดรอด (Survivorship Bias Report - R6)

| โดเมนเอกสาร (Domain) | Engine | จำนวนบรรทัดดิบทั้งหมด | จำนวนบรรทัดที่ผ่านฟิลเตอร์ | จำนวนบรรทัดที่ถูกตัดทิ้ง (Drop Count) | อัตราการทิ้ง (Drop Rate %) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Government** | Primary / Comp | `[ แถว ]` | `[ แถว ]` | `[ แถว ]` | `[ % ]` |
| **Finance** | Primary / Comp | `[ แถว ]` | `[ แถว ]` | `[ แถว ]` | `[ % ]` |
| **Academic** | Primary / Comp | `[ แถว ]` | `[ แถว ]` | `[ แถว ]` | `[ % ]` |
| **Receipt** | Primary / Comp | `[ แถว ]` | `[ แถว ]` | `[ แถว ]` | `[ % ]` |
| **รวมทั้งหมด** | **Consolidated** | `[ แถว ]` | `[ แถว ]` | `[ แถว ]` | `[ % ]` |

---

## 6. อ้างอิงเอกสารที่เกี่ยวข้อง
- **เอกสารกฎเหล็กหลัก (Single Source of Truth):** [CORE_RULES.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/CORE_RULES.md)
- **เอกสารสเปกฮาร์ดเทคนิคฉบับสมบูรณ์ (v2.2):** [SPECIFICATION_V2_2_HARDENED.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/docs/SPECIFICATION_V2_2_HARDENED.md)
- **บันทึกปัญหาและการแก้ไขเชิงวิศวกรรม:** [ISSUES.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/ISSUES.md)
- **บันทึกการตรวจสอบสัญญาอนุญาตสิทธิ์ข้อมูล:** [DATA_LICENSES.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/DATA_LICENSES.md)
- **สคริปต์ Pipeline หลัก:** [src/pipeline.py](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/src/pipeline.py) และ [pipeline.py](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/pipeline.py)
- **ชุดทดสอบ Pipeline:** [tests/test_pipeline.py](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/tests/test_pipeline.py)
- **รายงานผลเวอร์ชันเดิม (Scale 3):** [docs/real_benchmark_20/TIER3B_EVALUATION_REPORT.md](file:///c:/Users/Plam/Desktop/kaggle/I-PRD-i-dea/Thai-OCR-Error-Restorer/docs/real_benchmark_20/TIER3B_EVALUATION_REPORT.md)
