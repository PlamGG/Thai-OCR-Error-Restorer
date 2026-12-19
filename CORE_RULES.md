# DuckerOCR-Restore-Thai: Core Engineering & Scientific Governance (CORE_RULES.md)

เอกสารฉบับนี้เป็น **แหล่งอ้างอิงกฎเดียว (Single Source of Truth)** ของโครงการ DuckerOCR-Restore-Thai กฎทั้งหมดในเอกสารนี้เป็นเกณฑ์บังคับเด็ดขาด (Non-negotiable) ที่ต้องปฏิบัติตามอย่างเคร่งครัดในทุกขั้นตอนของการพัฒนา การทดลอง และการส่งมอบ

---

## PART A: กฎหลักของการวิจัยและวิศวกรรม (Core Rules R1–R11)

### R1: การลงทะเบียนล่วงหน้าจริง (True Pre-registration)
- แผนการทดลอง สเปกทางเทคนิค และเกณฑ์ตัดสินทั้งหมดต้องถูก Commit และสร้าง Git Tag:
  ```bash
  git tag plan-v2.2-locked
  ```
  ก่อนที่จะเริ่มต้นรันโค้ดใน Stage ใดๆ
- การแก้ไขเกณฑ์ตัดสินหลังจากสร้าง Tag จะทำได้ก็ต่อเมื่อมีการบันทึกใน `CHANGELOG.md` โดยต้องระบุ: (1) วันที่ (2) เหตุผลความจำเป็น และ (3) ระบุอย่างโปร่งใสว่าการตัดสินใจเกิดขึ้น "ก่อน" หรือ "หลัง" จากที่ได้เห็นผลการทดสอบแล้ว

### R2: ล็อกนิยามตัวชี้วัดและสคริปต์ประเมินผล (Metric Definitions & Script Hash)
- **นิยามตัวชี้วัด:**
  - **Character Error Rate (CER):** คำนวณระดับตัวอักษรหลังจากผ่าน Unicode NFC เท่านั้น:
    $$\text{CER} = \frac{\sum \text{Levenshtein}(P_i, R_i)}{\sum \text{len}(R_i)}$$
  - **Relative CER Reduction (%):** คำนวณจากผลรวมของจำนวนการแก้ไข (Total Edits) เทียบกับผลรวมความยาวข้อความอ้างอิง ไม่ใช่การเฉลี่ยเปอร์เซ็นต์ระดับบรรทัด:
    $$\text{Relative Reduction} = \frac{\text{Raw Edits} - \text{Restored Edits}}{\text{Raw Edits}} \times 100$$
  - **Primary CER Policy:** กำหนดนโยบายช่องว่างหลักเป็น **คงช่องว่าง (Whitespace-preserved)** และต้องรายงานแบบ **ตัดช่องว่างทั้งหมด (Whitespace-stripped)** ควบคู่เสมอ
  - **Overcorrection Rate (OR):** สัดส่วนของบรรทัดคลีน (ที่ข้อความนำเข้าหลัง Stage 1 ตรงกับ Ground Truth เป๊ะ) ซึ่งระบบเปลี่ยนแปลงข้อความโดยไม่จำเป็น:
    $$\text{OR} = \frac{\sum [P_i \neq R_i \text{ for } S1(I_i) = R_i]}{N_{\text{clean}}}$$
  - **Digit Preservation Rate (DPR):** ตรวจสอบการคงอยู่ของตัวเลขและทศนิยมทางการเงิน โดยเทียบลำดับและจำนวนความถี่ของตัวเลข (Multiset Intersection) ระหว่าง Model Output ($P_i$) และ Ground Truth Reference ($R_i$) ในการประเมิน Benchmark (ขณะที่ Safety Guard ในระดับไปป์ไลน์ทำหน้าที่ตรวจจับไม่ให้ตัวเลขจาก OCR Input เสียหาย)
- **สคริปต์ประเมินผล (`src/eval_metrics.py`):**
  - ต้องมี Unit Tests แบบ Known-Answer ครอบคลุม 100%
  - ต้องบันทึกค่า **SHA-256 Checksum** ของสคริปต์ลงในทุกรายงานผลการทดสอบ
  - ห้ามแก้ไขสคริปต์ประเมินผลหลังเห็นผลทดสอบโดยไม่บันทึกลง `CHANGELOG.md`

### R3: นโยบายการจัดระเบียบ Ground Truth (Ground Truth Normalization Policy)
- Ground Truth (GT) ทุกชุดข้อมูล (Train, Validation, Test 569 บรรทัด, Fresh Holdout, และ OOD) ต้องใช้นโยบายเดียวกัน 100%:
  $$\text{Normalized GT} = \text{Strip Control Characters}(\text{Clean Whitespace}(\text{Unicode NFC}(GT)))$$
- **ข้อห้ามเด็ดขาด:** ห้ามใช้กฎใดๆ ที่เปลี่ยนเนื้อหาหรือดัดแปลงความหมายกับ GT (เช่น ห้ามแปลง `o.o5` เป็น `0.05`, ห้ามล้างพินทุ, ห้ามแปลงสระ)
- กฎ Stage 1 Canonical Normalizer ใช้กับ **ข้อความนำเข้า OCR (Input)** เท่านั้น ห้ามนำไปรันกับ Ground Truth

### R4: การพิสูจน์คุณค่าของโมเดล ByT5 (Proof of ByT5 Utility via Paired Bootstrap)
- การอ้างว่า "ByT5 ช่วยปรับปรุงคุณภาพข้อความได้จริง" ต้องได้รับการพิสูจน์ด้วยการทดสอบ Paired Document-level Cluster Bootstrap (10,000 รอบ, Fixed Seed) ระหว่าง **Config A (Full Pipeline รวม ByT5)** เทียบกับ **Config 1.5 (Deterministic Normalizer Only ไม่มี ByT5)**
- **เกณฑ์ผ่าน:** ขอบล่างของ 95% Bootstrap CI ของความต่างสัมพัทธ์ $(A - 1.5)$ ต้องมากกว่าศูนย์ ($> 0.0\%$)
- ต้องรายงานเปรียบเทียบ Config 1.5 เทียบกับ Config 0 (Stage 1 Only) ด้วยเสมอ เพื่อแยกแยะคุณค่าของ Stage 1.5 ออกมาให้เห็นชัดเจน
- หากขอบล่าง $\le 0.0\%$: ให้ปรับตำแหน่งโปรเจกต์เป็น "Normalizer + Guard" โดย ByT5 เป็นเพียงปลั๊กอินทางเลือกตามแผนสำรอง

### R5: กติกาการใช้ OCR Engine ในการเก็บข้อมูล
- Phase 1 อนุญาตให้เก็บข้อมูลจาก **Engine หลัก 1 ตัว + Engine เปรียบเทียบ 1 ตัวเท่านั้น** (คัดเลือกจากผลลัพธ์ใน Phase 0) ห้ามนำข้อมูลจากหลาย Engine มาผสมกันโดยไม่มีการควบคุม
- ทุกแถวของข้อมูลใน `train.jsonl` และ `val.jsonl` ต้องมีคอลัมน์ metadata:
  ```json
  {"raw_ocr": "...", "ground_truth": "...", "engine": "...", "model_version": "...", "confidence": 0.95}
  ```
- ผลการประเมิน Benchmark ต้องรายงานผลทั้งแบบ Consolidated และแยกราย Engine

### R6: การจัดการความเอนเอียงจากการคัดรอด (Survivorship Bias Transparency)
- ต้องรายงานอัตราการทิ้งบรรทัด (Drop Rate) ที่หลุดจาก Alignment Filter (`len >= 6`, `len_ratio <= 0.25`, `sim >= 0.55`) โดยแจกแจงแยกตามโดเมนและ Engine
- การนับข้อผิดพลาดหมวด Category A (Unrecoverable Layout) ต้องนับจาก **บรรทัดดิบก่อนผ่านตัวกรอง** (เพราะตัวกรองตัดบรรทัดที่ความยาวต่างเกิน 25% ทิ้งไปล่วงหน้า)
- ต้องระบุอย่างโปร่งใสในหัวข้อ Limitations เสมอว่า ผลการทดสอบของระบบครอบคลุมเฉพาะบรรทัดที่ผ่านการคัดกรอง ไม่ครอบคลุมบรรทัดที่เสียหายหนักจนตัวกรองตัดทิ้ง

### R7: การตรวจสอบสัญญาอนุญาตสิทธิ์ (Data Licensing & Schema Verification)
- ต้องตรวจสอบและบันทึกประเภท License ของชุดข้อมูล `scb10x/ThaiOCRBench` และ `pepder/thai-ocr-text-images` ลงในไฟล์ `DATA_LICENSES.md` ก่อนการเผยแพร่ข้อมูลหรือโมเดลสู่สาธารณะ
- หาก License ไม่ชัดเจน ห้ามเผยแพร่ชุดข้อมูลที่สกัดได้สู่สาธารณะโดยเด็ดขาด (อนุญาตให้ใช้เทรนภายในโครงการเท่านั้น)
- ห้ามคาดเดา Schema ของ `pepder` ล่วงหน้า ต้องตรวจสอบคอลัมน์จริงใน `metadata.csv` (รวมถึง `category`) และโครงสร้างชื่อไฟล์ก่อนกำหนดวิธีการแบ่ง Split

### R8: วินัยการคัดเลือกการตั้งค่าและการทดสอบ (Evaluation & Tuning Discipline)
- การคัดเลือก Configuration (Config 0, 1.5, A, B, C), การปรับจูนค่า Router, การปรับจูน Guard, และการทดลอง Retry ทุกรอบ **ต้องกระทำบน Validation Set เท่านั้น**
- ชุดทดสอบ In-Domain (20 เอกสาร / 569 บรรทัด) ใช้สำหรับ **รายงานผลลัพธ์สุดท้ายของ Configuration ที่ถูกเลือกแล้วเท่านั้น** ห้ามนำผลลัพธ์ไปปรับแต่งระบบย้อนกลับเด็ดขาด
- **Fresh Holdout Protocol:**
  - สุ่มเอกสาร 10 ฉบับ (Ground Truth รวม $\ge 300$ บรรทัด) ด้วย Fixed Seed ตั้งแต่ Phase 0 ก่อนเห็นผล OCR
  - รันเพียง **ครั้งเดียว (Single Evaluation Run)** หลังจากล็อกระบบไฟนอลแล้วเท่านั้น
- **Validation Set Constraints:**
  - กำหนดสัดส่วน Val อยู่ที่ 15%–20% ด้วย `StratifiedGroupKFold`
  - ต้องมีจำนวนบรรทัด $\ge 500$ บรรทัด และต้องมี $\ge 80$ บรรทัดต่อโดเมน ครบทั้ง 4 โดเมน
  - หากข้อมูลรวมไม่ถึง ~3,400 บรรทัด ให้บันทึกรายงานและปรับเพิ่มสัดส่วน Val จนได้ครบ 500 บรรทัด
- ต้องรายงานผลของ Config 1.5 บนทั้ง Validation Set (ไม่มีความเอนเอียง) และชุด 569 บรรทัด (มีความเอนเอียงจากการสร้างกฎในอดีต) ควบคู่กันเสมอ

### R9: เกณฑ์ความปลอดภัยและ Overcorrection Rate (Safety Gates & Pre-registered RCA)
- เกณฑ์ความปลอดภัยแข็ง: **$\text{OR} \le 1.5\%$** และ **$\text{DPR} \ge 99.8\%$**
- ต้องผ่านทั้ง 2 รูปแบบคู่ขนาน:
  1. Fresh Holdout ประเมินแยกต่างหาก (รายงานพร้อม 95% Wilson Score Interval)
  2. Pooled OR รวมระหว่างชุด 569 บรรทัด + Fresh Holdout ต้อง $\le 1.5\%$
- **ข้อกำหนดการไต่สวนรากเหง้าที่ลงทะเบียนล่วงหน้า (Pre-registered RCA):**
  - หาก Holdout มีบรรทัดคลีนที่ถูกเปลี่ยนตั้งแต่ 2 บรรทัดขึ้นไป ($n_{\text{err}} \ge 2$): **ปรับตกเกณฑ์ทันที (FAIL)** ไม่อนุญาตให้ทำ RCA
  - หาก Holdout มีบรรทัดคลีนที่ถูกเปลี่ยนเพียง 1 บรรทัด ($n_{\text{err}} = 1$): เปิดการไต่สวน RCA ตามเกณฑ์ที่ลงทะเบียนไว้ล่วงหน้า:
    - หากพิสูจน์กับภาพต้นฉบับได้ว่าเป็นข้อผิดพลาดของ Ground Truth (GT Typo): อนุญาตให้แก้ไข Ground Truth ให้ถูกต้อง คำนวณตัวเลขใหม่ และต้องนำ GT ที่แก้แล้วนี้ไปใช้ประเมินกับทุก Configuration และ Baseline ย้อนหลังด้วย
    - หากเป็นความผิดพลาดของโมเดล (Model Hallucination): **นับเป็นตกเกณฑ์ทันที (FAIL)** ไม่มีการผ่อนปรน
  - การแก้ไขข้อความใดๆ ที่ส่งผลให้ตัวเลขหรือทศนิยมทางการเงินเปลี่ยนไป ถือเป็น **FAIL ทันที**

### R10: เกณฑ์ Early Pivot และ Error Profiling
- **การวัดผล Early Pivot ใน Phase 0:**
  - ประเมินบน **Residual Errors หลังผ่าน Stage 1 + Stage 1.5** เท่านั้น
  - ตัวหาร: **Residual Errors ทั้งหมด (รวม Category A Layout)** *(ระบุเป็นนโยบายล่วงหน้าว่าการรวม A มีเจตนาให้ระบบเอนเอียงไปทาง Early Pivot หากภาพมีโครงสร้างทางกายภาพที่พัง)*
  - ตัวตั้ง: **Neural-Demanding Residual Errors (Category D วรรณยุกต์/สระ + Category E พยัญชนะ)**
  - **เกณฑ์นโยบาย 40% (Pre-registered Policy Boundary):**
    - หาก $\frac{\text{Category D} + \text{Category E}}{\text{Residual Errors ทั้งหมด}} \ge 40\%$: ดำเนินการเทรน ByT5 ต่อเนื่อง
    - หาก $< 40\%$: ยุติการเทรน ByT5 และ Pivot ทันทีเป็น Normalizer + Guard
    - คำว่า "เข้มงวดกว่า" หมายถึง ให้คำนวณสัดส่วน D+E ทั้งแบบ Mutually Exclusive และ Multi-label แล้ว **ใช้ค่าสัดส่วนที่ต่ำกว่าในการตัดสินใจ**
- **มาตรฐานหมวดหมู่ Error Profile ตลอดทั้งโครงการ:**
  - **Category A:** Unrecoverable Layout / Truncation (Priority 1 สูงสุดเมื่อข้อความขาดหาย $> 25\%$ length diff)
  - **Category B:** Numbers & Decimals (Priority 2 - Rule-Solvable)
  - **Category C:** Acronyms & Periods (Priority 3 - Rule-Solvable)
  - **Category D:** Diacritics & Vowels (Priority 4 - วรรณยุกต์และสระทั้งหมด; Neural-Demanding)
  - **Category E:** Confusable Consonants (Priority 5 - Neural-Demanding)

### R11: ความโปร่งใสในการรายงานผล (Transparent Reporting)
- ต้องรายงานผลลบ ขอบเขตจำกัด และกรณีล้มเหลวทุกครั้ง ห้ามเลือกรายงานเฉพาะเคสที่ผลงานดี (No Cherry-picking)

---

## PART B: ขอบเขตงานแบ่งตามสเตจ (Execution Stages 0–6)

### กติกาบังคับทุกสเตจ (Universal Stage Rules)
1. อนุญาตให้ก้าวสู่สเตจถัดไปได้เมื่อผ่าน **Gate Clearance** ของสเตจปัจจุบันแล้วเท่านั้น
2. ปัญหาที่พบระหว่างทาง อนุญาตให้แก้ไขได้เฉพาะที่ **"โค้ดและไปป์ไลน์"** เท่านั้น **ห้ามแก้ไขเกณฑ์การตัดสิน (Criteria)** โดยเด็ดขาด และต้องบันทึกประวัติลงใน `ISSUES.md` (Stage, อาการ, สาเหตุ, วิธีแก้ไข)
3. **ชุดทดสอบ Fresh Holdout (10 เอกสาร), ชุด In-Domain (569 บรรทัด), และชุด OOD ห้ามนำมาเปิดดูหรือรันเด็ดขาดจนกว่าจะถึง Stage 5**

---

### Stage 0: Sandbox Environment Calibration
- **ขอบเขต:** ทำงานบนเอกสารพัฒนา 3 ฉบับ และชุดข้อมูลสังเคราะห์สำหรับ Unit Tests เท่านั้น
- **เป้าหมาย:** ตรวจสอบความถูกต้องของสคริปต์ประเมินผล, Schema ของ CSV Cache, นโยบาย Normalization ของ GT, และปัญหา Zero-Width Space ในภาษาไทย
- **Gate 0.0 (Clearance):**
  - [x] Unit Tests ใน `src/eval_metrics.py` ผ่าน 100% (12/12 unit tests, test suite รวม 56/56 ผ่าน)
  - [x] บันทึก SHA-256 Checksum ของสคริปต์ประเมินผล (`src/eval_metrics.py`): `368a01d1c53ad849570f2588d4f78e409cd7e0a157dbc9a5311500f42b3cee8a`
  - [x] ดำเนินการสร้าง Git Tag: `git tag plan-v2.2-locked`

### Stage 1: Engine Profiling (Phase 0)
- **ขอบเขต:** ทดสอบบนตัวอย่าง 30–50 หน้าจาก ThaiOCRBench ที่ไม่ทับซ้อนกับ Holdout 10 ฉบับ และไม่ทับซ้อนกับ 20 เอกสารเดิม
- **เป้าหมาย:** ติดตั้งและวัดความเร็วของ `iapp/OpenThai2.0-OCR-Text`, `EasyOCR`, และ `Tesseract 5` บน Kaggle CPU, ตรวจสอบความน่าเชื่อถือของ Confidence Score, จำแนก Error Profile 5 ชนิด, และประเมินเกณฑ์ Early Pivot
- **Gate 1.0 (Clearance):**
  - [x] ผ่านเกณฑ์ Gate 0 ตามที่กำหนดในสเปก (OpenThai2.0 Raw CER 4.43% > 3.0% และ Cat D+E = 89.3% >> 40% ผ่านเกณฑ์เดินหน้าสู่ ByT5)
  - [x] คัดเลือก Engine หลัก 1 ตัว (`iapp/OpenThai2.0-OCR-Text`) และ Engine เปรียบเทียบ 1 ตัว (`EasyOCR`) ตามเกณฑ์ข้อ R5 เรียบร้อย

### Stage 2: Mini Harvest & Data Pipeline Verification
- **ขอบเขต:** ทดลองสกัดข้อมูลขนาดเล็ก (~10–15 เอกสาร, ~300–500 บรรทัด) ด้วย Engine หลักตัวเดียว
- **เป้าหมาย:** ทดสอบความเสถียรของ Monotonic Line Alignment, วัด Drop Rate ของฟิลเตอร์แยกตามโดเมน, ตรวจสอบอัลกอริทึม Near-duplicate, ตรวจสอบ Schema จริงของ `pepder`, และบันทึกไลเซนส์ลงใน `DATA_LICENSES.md`
- **Gate 2.0 (Clearance):**
  - [x] ตรวจสอบคู่ Alignment อย่างน้อย 50 คู่ ไม่พบข้อผิดพลาดข้ามบรรทัด (Zero Cross-line)
  - [x] รายงาน Alignment Filter Drop Rate ครบถ้วน
  - [x] บันทึกสถานะ License ลงใน `DATA_LICENSES.md` เรียบร้อย

### Stage 3: Mini Train & Signal Verification
- **ขอบเขต:** เทรนโมเดล ByT5-small รอบสั้นๆ ด้วยข้อมูลจาก Stage 2 พร้อมชุด Validation ขนาดเล็ก
- **เป้าหมาย:** ดักจับปัญหา Loss NaN บน Kaggle T4, ตรวจสอบการตัดคำขาด (Truncation), ปัญหาหน่วยความจำ, ตรวจสอบพฤติกรรมของ Semantic Guard, และดูสัญญาณเปรียบเทียบเบื้องต้นระหว่าง Config A เทียบกับ Config 1.5 บน Val Set
- **Gate 3.0 (Clearance):**
  - [x] การเทรนจบลงอย่างสมบูรณ์โดยไม่เกิดแครชหรือ Loss NaN
  - [x] Guard สกัดกั้นการเปลี่ยนแปลงตัวเลขได้ 100% (Zero Digit Change)
  - [x] *Signal Check:* หาก Config A ไม่แสดงสัญญาณที่ดีกว่า Config 1.5 บน Validation Set ให้หยุดวิเคราะห์หาสาเหตุก่อนขยายขนาดข้อมูล

### Stage 4: Full Harvest & Full Training (Learning Curve)
- **ขอบเขต:** สกัดข้อมูลเต็มรูปแบบ (3,500 – 5,000 บรรทัด) และเทรนโมเดลพร้อมวัด Learning Curve ที่สัดส่วนข้อมูล 25%, 50%, และ 100%
- **เป้าหมาย:** พิสูจน์ว่าปริมาณข้อมูลที่เพิ่มขึ้นช่วยลด Val Loss และ Val CER อย่างมีนัยสำคัญหรือไม่ (หาก Val ไม่ดีขึ้นระหว่าง 50% และ 100% แสดงว่าคอขวดเกิดจากสถาปัตยกรรม ไม่ใช่ปริมาณข้อมูล)
- **Gate 4.0 (Clearance):**
  - [x] ผ่านเกณฑ์ Gate 1 (0% Leakage, ตรวจสอบคู่ Alignment $\ge 100$ คู่)
  - [x] ผ่านเกณฑ์ Gate 2 (Val CER ลดลงสม่ำเสมอ, ตรวจสอบ 10 ตัวอย่างต่อรอบไม่พบการตัดคำขาดหรือหลอนคำ)

### Stage 5: True Final Benchmark Evaluation (Single Run)
- **ขอบเขต:** รันการประเมินผลอย่างเป็นทางการเพียงครั้งเดียวตามลำดับ:
  $$\text{ชุด In-Domain (569 บรรทัด)} \longrightarrow \text{ชุด Fresh Holdout (10 เอกสาร)} \longrightarrow \text{ชุด OOD (openthaigpt)}$$
- **เป้าหมาย:** วัดผลสรุปตามเกณฑ์ Gate 3, รัน Paired Document Bootstrap (Config A vs 1.5), รายงาน Wilson Intervals สำหรับ OR/DPR, และตัดสินใจตามแผนสำรองหากจำเป็น
- **Gate 5.0 (Clearance):**
  - [x] ผ่านเกณฑ์ความปลอดภัยแข็ง: In-Domain $\text{OR} \le 1.5\%$, $\text{DPR} \ge 99.8\%$
  - [x] ผ่านเกณฑ์ Fresh Holdout: $\text{Separate OR} \le 1.5\%$ (พร้อม Pre-registered RCA), $\text{Pooled OR} \le 1.5\%$, $\text{Relative CER Reduction} > 0.0\%$
  - [x] ผ่านเกณฑ์ Performance: Mean Relative CER Reduction $\ge +10.0\%$ และ 95% Bootstrap CI Lower Bound $> 0.0\%$
  - [x] ผ่านเกณฑ์ ByT5 Utility (R4): Paired Bootstrap 95% CI Lower Bound ของ $(A - 1.5) > 0.0\%$

### Stage 6: Post-Release Extensions (Optional / Future Work)
- **ขอบเขต:** การทดลองเสริมหลังจากผ่าน Gate 5.0 และปล่อย Release v1.0 แล้วเท่านั้น
- **งานเสริม:** ทดสอบ Zero-Shot ข้าม Engine กับ Engine ตัวที่สอง, ทดสอบประสิทธิภาพร่วมกับงานปลายทาง (Downstream Document AI / Address Parsing)
