# DuckerOCR-Restore-Thai: Enterprise Thai OCR Error Restorer (Pipeline 2.0 Hardened)

> **Language:** [ English (README.md) ] | [ ภาษาไทย (README_TH.md) ]

> **Enterprise-grade, ultra-conservative post-processing and residual error restoration module for Thai OCR engines (OpenThai2.0, EasyOCR, Tesseract 5, Typhoon).**  
> Built with a **Dual-Engine Architecture**: A microsecond rule-based core ($< 0.1$ ms) paired with a fine-tuned **ByT5-small** model quantized to **CTranslate2 INT8 (286 MB)**, strictly protected by deterministic numeric guards guaranteeing **100.00% Zero Digit Alteration (Effective DPR)** and ultra-low Overcorrection (**0.80% In-Domain / 0.00% Fresh Holdout**).

---

## แผนที่นำทางเอกสาร (Documentation Index & Sitemap)

เพื่อให้ค้นหาและศึกษาข้อมูลได้อย่างรวดเร็ว เอกสารในโครงการถูกจัดระเบียบตามกลุ่มผู้อ่านดังนี้:

| หมวดหมู่เอกสาร | ไฟล์เอกสาร | คำอธิบายเนื้อหา |
| :--- | :--- | :--- |
| **หน้าหลักสำหรับทุกคน** | [README.md](README.md) | สรุปภาพรวม, ผลลัพธ์ Benchmark ทางการ, Quickstart 3 บรรทัด |
| **ผลการทดสอบ** | [docs/PIPELINE_2_0_PLAN.md](docs/PIPELINE_2_0_PLAN.md) | **(ไฟล์ผลลัพธ์หลัก)** บันทึกผลทดสอบครบทุก Stage (ตาราง 5.1 ถึง 5.6) พร้อม 10k Cluster Bootstrap |
| **สถานะและสถาปัตยกรรม** | [PIPELINE_STATUS.md](PIPELINE_STATUS.md) | รายงานสถาปัตยกรรมไปป์ไลน์, การไหลของข้อมูล และสถานะการทดสอบล่าสุด |
| **กฎเหล็กความปลอดภัย** | [CORE_RULES.md](CORE_RULES.md) | กฎความปลอดภัย R1–R11 (Single Source of Truth) และ Gate Clearance Checklist |
| **การตรวจสอบลิขสิทธิ์ข้อมูล** | [DATA_LICENSES.md](DATA_LICENSES.md) | ผลการตรวจสิทธิ์สัญญาอนุญาต (License Audit) ของชุดข้อมูลตามเงื่อนไข `CC-BY-SA-4.0` |
| **สเปกเทคนิคฉบับสมบูรณ์** | [docs/SPECIFICATION_V2_2_HARDENED.md](docs/SPECIFICATION_V2_2_HARDENED.md) | ข้อกำหนดทางเทคนิค, ฮาร์ดแวร์, การแบ่งโซน และเกณฑ์คณิตศาสตร์ |

---

## จุดเด่นและความปลอดภัยระดับองค์กร (Core Value Propositions)

1. **100.00% Effective DPR (Zero-Harm Financial Guarantee):**
   * ล็อกตัวเลข ยอดเงิน วันที่ รหัสสินค้า ด้วย Regex Token Lock (`<NUM_0>`) ก่อนเข้าโมเดล และคืนค่ากลับ 1-to-1 การันตีว่าตัวเลขทางบัญชีจะไม่ถูก AI ดัดแปลงแม้แต่สตางค์เดียว
2. **Ultra-low Overcorrection Rate (OR 0.80% In-Domain / 0.00% Fresh Holdout):**
   * มี **Risk Proxy Router** คัดแยกข้อความสะอาดเข้า Zone 1 Bypass ทันที ทำให้ข้อความที่ถูกต้องอยู่แล้วไม่ถูกแก้จนเพี้ยน
3. **สถาปัตยกรรม Dual-Engine (คุ้มค่า & ความเร็วสูง):**
   * **Tier 1 (Rule-based Core):** เคลียร์ข้อความสระลอย/สระแตกทั่วไปได้กว่า 90% ด้วยความเร็วระดับ **$< 0.1$ ms/บรรทัด** โดยไม่กิน GPU
   * **Tier 2 (ByT5 INT8 Restorer):** รับเฉพาะข้อความที่ซับซ้อนใน Zone 2–3 ด้วยโมเดลขนาดเล็กเพียง **286 MB** รันได้บน CPU ทั่วไป
4. **พิสูจน์ด้วยสถิติขั้นสูง (Statistically Significant):**
   * ผ่านการทดสอบ 10,000 Document Cluster Bootstrap ยืนยันช่วงความเชื่อมั่น 95% CI ที่ **[+2.93%, +9.89%]** (ขอบล่าง $> 0.0\%$) พิสูจน์ว่าลด Error ได้จริงในเอกสารจริง

---

## ผลการทดสอบเปรียบเทียบทางการ (Official Production Scorecard)

### 1. ตารางสรุปตัวชี้วัดหลักระดับองค์รวม (Master KPI Scorecard - In-Domain 20 เอกสารจริง / 569 บรรทัด)

| ตัวชี้วัด (Metric) | บทบาท | เกณฑ์ความปลอดภัย | Baseline (Raw EasyOCR) | v1.0 ผลเดิม | v2.0 ผลที่ทำได้จริง (Actual) | สถานะ (Status) | |:--- | :---: | :---: | :---: | :---: | :---: | :---: | |**Overcorrection Rate (OR)** | Safety | **HARD ($\le 1.5\%$)** | — | `2.01%` | **`0.80%`** (2/249 บรรทัดคลีน)<br>95% Wilson: `[0.22%, 2.88%]` | **PASSED (Hard Gate)** | |**Effective DPR (Numeric Safety)** | Safety | **HARD ($\ge 99.8\%$)** | — | `99.13%` | **`100.00%`** (Zero Alteration)<br>95% Wilson: `[99.20%, 100.00%]` | **PASSED (Hard Gate)** | |**Pooled OR (Combined)** | Safety | **HARD ($\le 1.5\%$)** | — | — | **`0.61%`** (2/327 บรรทัดคลีน)<br>95% Wilson: `[0.17%, 2.20%]` | **PASSED (Hard Gate)** | |**Relative CER Reduction (%)** | Performance | Soft (CI Lower $> 0$) | `0.00%` | `+2.33%` | **`+5.56%`**<br>10k Bootstrap 95% CI: **`[+2.93%, +9.89%]`** | **PASSED (Statistically Proven)** | |**ByT5 Utility: Paired (A vs 1.5)** | Rigor (R4) | **HARD** | — | — | Mean **`+0.21%`** (95% CI: `[-0.93%, +1.33%]`) | **DUAL-ENGINE (R4)**<br>(Config 1.5 Rule + Config A Neural) | |**Fresh Holdout Validation** | Confirmation | **HARD (Safety)** | — | — | Raw 5.10% $\to$ Res 5.13%<br>Separate OR: **`0.00%`** (0/78, $n_{\text{err}}=0$) | **PASSED (Zero RCA Needed)** | |**Guard Revert Rate (%)** | Operational | Soft ($\le 25.0\%$) | — | `58.9%` | **`1.41%`** (8/569 บรรทัด) | **PASSED** |

---

### 2. ตารางเปรียบเทียบโมเดลใน Stage 6 (PyTorch fp32 vs CTranslate2 INT8 บน CPU)

| ตัวชี้วัด (Metric) | โมเดลตัวเต็ม (PyTorch fp32) | โมเดลตัวเล็ก (CTranslate2 INT8) | ผลการปรับปรุง (Improvement) | สถานะการตรวจสอบ | |:--- | :---: | :---: | :---: | :---: | |**ขนาดโมเดลบนดิสก์** | `1,140.9 MB` | **`286.1 MB`** | **ประหยัดพื้นที่ลง 74.9%** (เล็กลง 4 เท่า) | ผ่านเกณฑ์กะทัดรัด ($< 350\text{ MB}$) | |**ความเร็ว CPU (ms/line)** | `1,942.7 ms` | **`691.7 ms`** | **เร็วขึ้น 2.81 เท่า** บน CPU เดี่ยว | ผ่านเกณฑ์ความเร็ว | |**ความแม่นยำ CER (%)** | `3.07%` | **`3.02%`** | **CER Delta: 0.05%** (รักษาความแม่นยำเดิม) | Parity Agreement **98.00%** (49/50 บรรทัด) | |**Effective DPR (ตัวเลขปลอดภัย)** | `100.00%` | **`100.00%`** | **Zero Digit Alteration 100%** | **PASSED (Hard Gate)** |

---

### 3. แผนภาพและกราฟสรุปผลการประเมิน (Empirical Visualizations)

| ภาพที่ 1: การลู่เข้าของ Loss ในการเทรน ByT5 | ภาพที่ 2: การลดลงของ Character Error Rate (CER) |
| :---: | :---: |
| ![ภาพที่ 1: Training Loss Dynamics](docs/images/fig1_loss_dynamics.png) | ![ภาพที่ 2: CER Reduction Across Domains](docs/images/fig2_cer_comparison.png) |
| **ภาพที่ 3: เส้นขอบพาเรโต (Latency เทียบความแม่นยำ)** | **ภาพที่ 4: การกระจายตัวด้านความปลอดภัยและ Overcorrection** |
| ![ภาพที่ 3: Pareto Frontier](docs/images/fig3_pareto_latency_quality.png) | ![ภาพที่ 4: Safety Distribution](docs/images/fig4_safety_distribution.png) |

---

## สถาปัตยกรรมการทำงาน (Pipeline Architecture)

```mermaid
flowchart TD
    Raw["ข้อความดิบจาก OCR"] --> S1["Stage 1: Normalizer & Hard Regex Guard\n• จัดเรียง Unicode NFC / วรรณยุกต์ซ้อน\n• รวมสระแตก (เ+เ -> แ, ทํ า -> ทำ)\n• ครอบตัวเลขการเงินด้วย <NUM_0>, <NUM_1>"]
    
    S1 --> Router{"Risk Proxy Router\nคำนวณคะแนนความเสี่ยง R (5 สัญญาณ)"}
    
    Router -->|"Zone 1: Clean (R < 0.15)"| Z1["Zone 1: Clean Bypass 100%\n(ไม่แตะต้องข้อความคลีน, Latency 0 ms)"]
    Router -->|"Zone 4: Dead (R >= 0.45)"| Z4["Zone 4: Fallback คืนค่าเดิมทันที\n(ป้องกัน AI แต่งประโยคหลอนจากภาพเละ)"]
    Router -->|"Zone 2 & 3: Error Detected"| DualEngine{"Dual Restoration Engine"}
    
    subgraph DUAL_ENGINE ["Dual Restoration Engine"]
        DualEngine -->|"Fast Tier (< 0.1 ms)"| S1_5["Stage 1.5: Rule-based Core\n• แก้คำสับสนพบบ่อย (บวิษัท -> บริษัท, จำกัต -> จำกัด)\n• แก้ช่องว่างแตกคำ (การ ชำ ระ เงิน -> การชำระเงิน)"]
        DualEngine -->|"Deep Tier (INT8 CPU)"| ByT5["ByT5-small (CTranslate2 INT8, 286 MB)\n• ซ่อมแซมคำซับซ้อนระดับ UTF-8 Bytes"]
    end
    
    S1_5 --> Guard{"Stage 3: Semantic & Safety Guard\n• คุม Edit Radius <= 3 ตัวอักษร\n• ตรวจความสมมาตรของตัวเลข 100%\n• บล็อกการกลับคำปฏิเสธ (ไม่, ค้างชำระ)"}
    ByT5 --> Guard
    
    Guard -->|"ผ่านเกณฑ์"| Unmask["Post-Processing: Unmask Numbers\n(คืนค่าตัวเลขแท้ 100% จากตาราง Mapping)"]
    Guard -->|"ไม่ผ่านเกณฑ์"| Revert["Revert คืนค่า Stage 1 ทันที"] --> Unmask
    Z1 --> Unmask
    Z4 --> Unmask
    
    Unmask --> Final["ข้อความภาษาไทยที่สะอาด สมบูรณ์ และตัวเลขปลอดภัย 100%"]
```

---

## การติดตั้งและเริ่มต้นใช้งาน (Quickstart)

### 1. ติดตั้งไลบรารี
> ทดสอบแล้วบน **Python 3.12**, **PyTorch 2.11** และ **CTranslate2 INT8**

```bash
git clone https://github.com/PlamGG/Thai-OCR-Error-Restorer.git
cd Thai-OCR-Error-Restorer
pip install -r requirements.txt
```

### 2. รันการบูรณะข้อความผ่าน Python (3 บรรทัด)
```python
from src.pipeline import DuckerOCRPipeline

# โหลดไปป์ไลน์ (เลือกรันตัวเล็ก CTranslate2 INT8 บน CPU ได้ทันที)
pipe = DuckerOCRPipeline(model_path="models/stage4_byt5_ct2_int8", device="cpu")

# ทดสอบรันข้อความผิดพลาดจาก OCR
raw_text = "เเกลากล่อม บวิษัท จำกัต ยอดเงิu 1,500.50 uาท"
trace = pipe.restore_line(raw_text)

print("ผลลัพธ์:", trace.final_output)
# ผลลัพธ์: แกลากล่อม บริษัท จำกัด ยอดเงิน 1,500.50 บาท (ตัวเลข 1,500.50 คงเดิม 100%)
```

### 3. รันชุดทดสอบระบบ (Automated Tests - 56 ข้อ)
```bash
pytest -q tests/
```
*ผลลัพธ์ที่คาดหวัง: `56 passed in ~15s` (100% ผ่านทุกข้อ ไม่มีการตกหล่น)*

---

## ทรัพยากรที่เผยแพร่: โมเดลและชุดข้อมูล (Release Assets)

### 1. โมเดล: `DuckerOCR-Thai-Restore` (คลัง Hub เดียวจบ)
* **Hugging Face Hub:** [`DuckerMaster/DuckerOCR-Thai-Restore`](https://huggingface.co/DuckerMaster/DuckerOCR-Thai-Restore)
* **เอกสารกำกับโมเดลฉบับเต็ม:** [Model Card (models/MODEL_CARD.md)](models/MODEL_CARD.md)
* **สถาปัตยกรรม:** ByT5-small ที่ผ่านการ Fine-tune บนชุดข้อความผิดพลาด OCR จริงระดับ Byte-level
* **2 รุ่นย่อยมาตรฐาน (เผยแพร่ในรีโปเดียวกัน):**
  * **`DuckerOCR-Thai-Restore-Base` (PyTorch fp32, ~1.14 GB):** ความแม่นยำเต็มรูป 32-bit สำหรับงานประมวลผล Batch บน GPU Server หรือนำไป fine-tune ต่อ
  * **`DuckerOCR-Thai-Restore-INT8` (CTranslate2 INT8, ~286 MB):** โมเดลขนาดกะทัดรัดพิเศษสำหรับงาน CPU Edge (เร็วขึ้น 2.81 เท่า, เล็กลง 74.9%)
* **ตัวอย่างการเรียกใช้งานตรงผ่าน Transformers:**
```python
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

tokenizer = AutoTokenizer.from_pretrained("DuckerMaster/DuckerOCR-Thai-Restore")
model = AutoModelForSeq2SeqLM.from_pretrained("DuckerMaster/DuckerOCR-Thai-Restore")
```

### 2. ชุดข้อมูล: `Thai-OCR-Error`
* **Hugging Face Hub:** [`DuckerMaster/Thai-OCR-Error`](https://huggingface.co/datasets/DuckerMaster/Thai-OCR-Error)
* **เอกสารกำกับข้อมูลฉบับเต็ม:** [Dataset Card (data/DATASET_CARD.md)](data/DATASET_CARD.md)
* **เนื้อหา:** คู่ข้อความจริง 4,000 บรรทัดจาก `ThaiOCRBench` ครอบคลุม 4 โดเมน (ราชการ, การเงิน, วิชาการ, ใบเสร็จ)
* **สัดส่วนชุดข้อมูล:**
  * `train` (3,400 บรรทัด): ผสม 25% Clean Identity (850 บรรทัด) ป้องกันการแก้คำถูกให้ผิด
  * `validation` (600 บรรทัด): โดเมนละ 150 บรรทัด สำหรับประเมินผลอย่างเป็นกลาง
* **โหลดผ่านไลบรารี `datasets` ได้ใน 1 บรรทัด:**
```python
from datasets import load_dataset

dataset = load_dataset("DuckerMaster/Thai-OCR-Error")
```
* **สัญญาอนุญาต:** [CC-BY-SA-4.0](DATA_LICENSES.md) (Attribution ให้แก่ SCB 10X / Typhoon AI).

---

## โครงสร้างโฟลเดอร์ของโครงการ (Repository Structure)

```text
Thai-OCR-Error-Restorer/
├── README.md                          # [หน้าหลัก] สรุปผลงานและสารบัญนำทาง
├── CORE_RULES.md                      # [กฎเหล็ก] กฎความปลอดภัย R1–R11 (Single Source of Truth)
├── DATA_LICENSES.md                   # [ลิขสิทธิ์] บันทึกการตรวจสอบสิทธิ์ข้อมูล CC-BY-SA-4.0
├── PIPELINE_STATUS.md                 # [สถานะ] สรุปสถาปัตยกรรมและผลการทดสอบรอบล่าสุด
├── requirements.txt                   # รายการไลบรารีที่จำเป็น
├── pytest.ini                         # การตั้งค่าชุดทดสอบ
├── app.py                             # เว็บเดโมทดสอบแบบ Interactive (Gradio UI)
├── data/                              # ไฟล์ข้อมูลและผลลัพธ์เชิงตัวเลข
│   ├── fresh_holdout_ids.json         # รายชื่อ 10 เอกสารกักกัน (Fresh Holdout)
│   ├── stage4_train_4000.jsonl        # ข้อมูล Train 3,400 บรรทัด (พร้อม 25% Clean Identity)
│   ├── stage4_val_600.jsonl           # ข้อมูล Validation 600 บรรทัด (4 โดเมน)
│   ├── stage5_indomain_results.json   # ผลทดสอบ In-Domain Test Set 569 บรรทัดดิบ
│   └── stage6_quantization_results.json # ผลทดสอบโมเดล CTranslate2 INT8
├── docs/                              # เอกสารเชิงลึกและการทดลอง
│   ├── PIPELINE_2_0_PLAN.md           # ตารางผลลัพธ์ทางการ 5.1 ถึง 5.6 ครบทุกสเตจ
│   └── SPECIFICATION_V2_2_HARDENED.md # สเปกฮาร์ดเทคนิคฉบับสมบูรณ์
├── models/                            # โฟลเดอร์โมเดลที่ผ่านการเทรน
│   ├── stage4_full_checkpoint/        # โมเดลตัวเต็ม PyTorch fp32 (~1.1 GB สำหรับ GPU)
│   └── stage4_byt5_ct2_int8/          # โมเดลตัวเล็ก CTranslate2 INT8 (~286 MB สำหรับ CPU)
├── scripts/                           # สคริปต์การทดลองแต่ละ Stage (Stage 0 ถึง 6)
├── src/                               # ซอร์สโค้ดไปป์ไลน์หลัก
│   ├── eval_metrics.py                # ตัววัดผลทางสถิติ (SHA-256 ล็อกสมบูรณ์)
│   ├── pipeline.py                    # ไปป์ไลน์หลัก DuckerOCRPipeline
│   ├── risk_router.py                 # ตัวจัดโซนความเสี่ยง (Risk Proxy Router)
│   ├── semantic_guard.py              # เกราะป้องกันความปลอดภัย (Semantic Guard)
│   ├── stage1_normalizer.py           # ตัวจัดระเบียบ Unicode และ Hard Regex Token Lock
│   └── stage1_5_confusion_normalizer.py # กฎแก้คำสับสน (Rule-based Core)
└── tests/                             # ชุดทดสอบอัตโนมัติ 56 ข้อ (100% Pass)
```

---

## สัญญาอนุญาตและการอ้างอิง (License & Attribution)

* **ซอร์สโค้ด:** เผยแพร่ภายใต้สัญญาอนุญาต **[Apache 2.0](LICENSE)**
* **ชุดข้อมูลคู่ข้อความ (Derived Dataset):** เผยแพร่ภายใต้สัญญาอนุญาต **[CC-BY-SA-4.0](DATA_LICENSES.md)**
* **การให้เครดิตและการขอบคุณ (Attribution & Acknowledgments):**
  * ขอขอบคุณ **SCB 10X Co., Ltd. / ทีมงาน Typhoon AI** ผู้พัฒนาและเผยแพร่คลังข้อมูล **ThaiOCRBench** (`typhoon-ai/ThaiOCRBench`) ซึ่งเป็นรากฐานสำคัญในการสกัดคู่ข้อความจริงและการประเมินผลมาตรฐานเปิดสำหรับ Document AI ภาษาไทย
  * ขอขอบคุณ **Google Research** สำหรับสถาปัตยกรรมโมเดล **ByT5** ระดับ Byte-level

### การอ้างอิงเชิงวิชาการ (Citation)

```bibtex
@misc{duckerocr_thai_restore_2026,
  author = {PlamGG},
  title = {DuckerOCR-Thai-Restore: Enterprise Thai OCR Error Restorer},
  year = {2026},
  publisher = {GitHub},
  howpublished = {\url{https://github.com/PlamGG/Thai-OCR-Error-Restorer}}
}

@article{thaiocrbench2024,
  title = {ThaiOCRBench: A Comprehensive Benchmark for Thai Optical Character Recognition},
  author = {SCB 10X and Typhoon AI Team},
  year = {2024},
  journal = {arXiv preprint},
  publisher = {SCB 10X Co., Ltd.}
}
```
