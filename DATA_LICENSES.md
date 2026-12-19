# DuckerOCR-Restore-Thai: Data Licensing Audit Log (DATA_LICENSES.md)

บันทึกการตรวจสอบสัญญาอนุญาตสิทธิ์ (Data Licenses) ตามกฎ **R7 ใน CORE_RULES.md** ก่อนการเผยแพร่ชุดข้อมูลหรือโมเดลสู่สาธารณะ

---

## 1. ผลการตรวจสอบชุดข้อมูลต้นทาง (Source Repositories Audit)

| แหล่งข้อมูล (Source Repo) | ประเภทข้อมูล | สัญญาอนุญาตสิทธิ์ที่ระบุ (Declared License) | สถานะการตรวจสอบ (Audit Status) | สิทธิ์ในการเผยแพร่ต่อ (Redistribution Rights) | |:--- | :--- | :---: | :---: | :--- | |**`typhoon-ai/ThaiOCRBench`** (scb10x) | ภาพเอกสารราชการ, การเงิน, ตาราง, KIE (702 หน้า) | **`CC-BY-SA-4.0`** | `AUDITED_AND_VERIFIED` | อนุญาตให้เผยแพร่ต่อ (ShareAlike) ภายใต้เงื่อนไข Attribution และ ShareAlike | |**`pepder/thai-ocr-text-images`** | ภาพตัดคำเดี่ยวจาก PDF ไทย (13 ภาพตัวอย่าง) | **`CC-BY-4.0`** | `AUDITED_AND_VERIFIED` | อนุญาตให้เผยแพร่ต่อและใช้งานเชิงพาณิชย์ได้ โดยต้องให้เครดิตผู้สร้าง (Attribution) | |**`openthaigpt/thai-ocr-evaluation`** | ชุดทดสอบภายนอก (OOD Benchmark) | **`CC-BY-SA-4.0`** | `AUDITED_AND_VERIFIED` | ใช้สำหรับประเมินผล Zero-shot ตามเงื่อนไข ShareAlike |

---

## 2. ผลการตรวจสอบ Schema ของชุดข้อมูล (Schema Verification)
- **`typhoon-ai/ThaiOCRBench`:**
  - รูปแบบ: Parquet (`0.parquet`)
  - โครงสร้างคอลัมน์: `Id`, `bytes` (ภาพเอกสาร), `path`, `Task`, `question`, `answer` (Ground Truth), `category`
- **`pepder/thai-ocr-text-images`:**
  - รูปแบบ: ImageFolder พร้อม `metadata.csv`
  - จำนวนข้อมูล: 13 ภาพ (`pdf_1.png` – `pdf_13.png`)
  - โครงสร้างคอลัมน์: `file_name`, `text`, `category` (ค่าทั้งหมดคือ `document_th`)
  - *ข้อสรุปเชิงวิศวกรรม:* เนื่องจากชุดข้อมูลมีเพียง 13 ตัวอย่าง จึงไม่สามารถใช้เป็นแหล่งสกัดข้อมูลหลักสำหรับการเทรนได้ (แหล่งเก็บข้อมูลหลัก 100% ต้องใช้ `ThaiOCRBench`)

---

## 3. นโยบายการเผยแพร่ Derived Dataset (Public Release v1.0)
- **สถานะ:** ได้รับอนุมัติสิทธิ์ (All Licenses Verified)
- ชุดข้อมูลข้อความ Derived OCR Pair Dataset ที่สกัดได้สามารถเผยแพร่สู่สาธารณะบน Hugging Face Hub ได้ภายใต้สัญญาอนุญาต **`CC-BY-SA-4.0`**
- ข้อกำหนด: ทุกแถวใน Derived Dataset ต้องระบุคอลัมน์ `"source": "ThaiOCRBench"` พร้อมระบุลิงก์ต้นทางของ Typhoon-AI / SCB10X ใน Model Card และ Dataset Card
