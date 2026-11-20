# DuckerOCR-Restore-Thai: Data Licensing Audit Log (DATA_LICENSES.md)

บันทึกการตรวจสอบสัญญาอนุญาตสิทธิ์ (Data Licenses) ตามกฎ **R7 ใน CORE_RULES.md** ก่อนการเผยแพร่ชุดข้อมูลหรือโมเดลสู่สาธารณะ

---

## 1. การตรวจสอบชุดข้อมูลต้นทาง (Source Repositories)

| แหล่งข้อมูล (Source Repo) | ประเภทข้อมูล | สัญญาอนุญาตสิทธิ์ที่ระบุ (Declared License) | สถานะการตรวจสอบ (Audit Status) | สิทธิ์ในการเผยแพร่ต่อ (Redistribution Rights) |
| :--- | :--- | :--- | :---: | :--- |
| **`scb10x/ThaiOCRBench`** | ภาพเอกสารราชการ, การเงิน, ตาราง, KIE | *(รอตรวจใน Stage 2 จาก HF metadata tag)* | `PENDING_AUDIT` | หากเป็น Open License (CC-BY / Apache) จึงจะอนุญาตให้เผยแพร่ Derived Text Data |
| **`pepder/thai-ocr-text-images`** | ภาพตัดบรรทัดเดี่ยวจาก PDF ไทย | *(รอตรวจใน Stage 2 จาก HF metadata tag)* | `PENDING_AUDIT` | หากไม่ระบุ License ชัดเจน **ห้ามเผยแพร่ข้อมูลสู่สาธารณะ** (ใช้สำหรับเทรนภายในเท่านั้น) |
| **`openthaigpt/thai-ocr-evaluation`** | ชุดทดสอบภายนอก (OOD Benchmark) | *(รอตรวจใน Stage 2)* | `PENDING_AUDIT` | ใช้ประเมินผลแบบ Zero-shot เท่านั้น ไม่มีการนำมาฝึกหรือดัดแปลง |

---

## 2. นโยบายการเผยแพร่ Derived Dataset (Public Release v1.0)
- **เงื่อนไขบังคับ:** จะเผยแพร่ Derived Dataset ได้ก็ต่อเมื่อข้อมูลบรรทัดนั้นๆ สกัดมาจากชุดข้อมูลที่มี License เปิดชัดเจนเท่านั้น
- ทุกตัวอย่างข้อความที่เผยแพร่ต้องระบุคอลัมน์ `"source"` และคำประกาศเกียรติคุณ (Attribution) ตามเงื่อนไขของสัญญาอนุญาต
