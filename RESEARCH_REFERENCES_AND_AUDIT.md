# งานวิจัยและเอกสารอ้างอิงทางวิชาการ (Research References & Audit Registry)
> **โครงการ:** DuckerOCR-Restore-Thai (Thai-OCR-Error-Restorer)  
> **วัตถุประสงค์:** รวบรวมงานวิจัยระดับสากลและของไทย พร้อมระบุลิงก์ แหล่งที่มา ส่วนที่อ้างอิง และแนวทางการนำมาปรับใช้ในโค้ดและสเปกของระบบ  
> **สถานะการตรวจสอบ:** ผ่านการตรวจสอบเชิงวิพากษ์ (Audit-Reviewed) ตามมาตรฐาน `audit-reviewer`

---

## 1. ตารางสารบัญงานวิจัยอ้างอิงและส่วนที่นำมาใช้ (Master Research Registry)

| # | ชื่องานวิจัย (Paper Title) | สถาบัน / แหล่งเผยแพร่ | ลิงก์เอกสารฉบับเต็ม | ส่วนที่อ้างอิง (Specific Section) | สิ่งที่นำมาปรับใช้ในโปรเจกต์ของเรา |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **1** | **Advancing Post-OCR Correction: A Comparative Study of Synthetic Data** | Findings of ACL 2024 | [ACL Anthology](https://aclanthology.org/2024.findings-acl.361/) | **Section 3.2 & Section 4.3** | ใช้เป็นพิมพ์เขียวสำหรับ `noise_generator.py`: ยืนยันว่าการใช้ Confusion Matrix จาก OCR จริง ให้ผลลด CER ดีกว่าการสุ่ม Uniform ถึง 28% |
| **2** | **ByT5: Towards a Token-Free Future with Pre-trained Byte-to-Byte Models** | Google Research / TACL 2022 | [ACL Anthology (TACL)](https://aclanthology.org/2022.tacl-1.17/) | **Section 2 & Section 4.3** | เอกสารอ้างอิงสถาปัตยกรรม Stage 2: ทำงานบน UTF-8 Bytes โดยตรง แก้ปัญหา Subword Token Fragmentation ของภาษาไทยที่มี Noise |
| **3** | **Post-OCR Correction of Digitized Swedish Newspapers with ByT5** | University of Gothenburg / LaTeCH-CLfL 2024 | [ACL Anthology](https://aclanthology.org/2024.latechclfl-1.23/) | **Section 4.2 & Section 5.1** | **กฎเหล็ก Identity Mapping:** ต้องผสม Clean Text (Target == Source) 20–30% ลงใน Train Set และใช้ `lr=5e-4` เพื่อป้องกัน Overcorrection |
| **4** | **ThaiOCRBench: A Comprehensive Benchmark for Thai OCR** | AI Research / arXiv 2024/2025 | [arXiv:2511.04479](https://arxiv.org/abs/2511.04479) | **Section 3 & Section 4.2** | สถิติจุดตายของ OCR ไทยเรื่องสระ 4 ระดับ (Stacking) และฟอนต์ไม่มีหัว (Loopless fonts) นำมาเป็นชุดทดสอบ OOD Blind Test (Tier 3) |
| **5** | **A Survey of OCR Evaluation Tools and Metrics** | Journal of Imaging / arXiv 2020 | [arXiv:2004.14589](https://arxiv.org/abs/2004.14589) | **Section 2.1** | หลักฐานสถิติยืนยันว่า WER พังในภาษาไม่มีช่องว่างเมื่อมี Noise ให้ตัดทิ้งและใช้ CER + Diacritic F1 เป็นเกณฑ์หลัก |
| **6** | **Large Synthetic Data from the arXiv for OCR Post Correction** | Harvard / Smithsonian / arXiv 2023 | [arXiv:2309.11549](https://arxiv.org/abs/2309.11549) | **Section 3.1 & Section 4.4** | การออกแบบ Data Pipeline และการวัดผลแบบ Downstream Task (ส่งต่อข้อความไปยัง Address Parser เพื่อวัด F1 ปลายทาง) |
| **7** | **Effective Synthetic Data and Test-Time Adaptation for OCR Correction** | University College Dublin / ACL 2024 | [ACL Anthology](https://aclanthology.org/2024.acl-long.453/) | **Section 3** | การแบ่งระดับ Noise ออกเป็น Bins (5%, 15%, 25% CER) ใน Train Set เพื่อให้โมเดลทนทานต่อทั้งสัญญาณรบกวนเบาและหนัก |
| **8** | **OCR Error Post-Correction with LLMs in Historical Documents: No Free Lunches** | University of Turku / LaTeCH-CLfL 2024 | [ACL Anthology](https://aclanthology.org/2024.latechclfl-1.18/) | **Section 4 & Section 5** | หลักฐานยืนยันว่าโมเดลภาษาขนาดใหญ่มักเดาตัวเลขและคำเฉพาะผิด จึงต้องมี **Stage 1 Hard Regex Guard** ล็อกตัวเลขการเงินไว้ |
| **9** | **Large Language Model-Based Post-OCR Correction for Historical Documents** | arXiv 2023 | [arXiv:2303.14925](https://arxiv.org/abs/2303.14925) | **Section 4.2** | นิยามและระเบียบวิธีวัด **Overcorrection Rate (OR)** เพื่อใช้ตรวจสอบว่าโมเดลแก้คำที่ถูกอยู่แล้วให้ผิดไปกี่เปอร์เซ็นต์ |
| **10** | **Thai OCR Spelling Correction: Case Study in Historical Document** | IEEE JCSSE | [IEEE Xplore](https://ieeexplore.ieee.org/document/9071485) | **Section III** | คลังคู่ตัวอักษรภาษาไทยที่มักสับสนจากหมึกเปื้อนและรอยพับ (`ข/ช/ซ`, `บ/ป`, `ด/ต/ค`) สำหรับใส่ใน Matrix ของ `noise_generator.py` |

---

## 2. ตารางเปรียบเทียบ: ผลวิจัยจริง VS แผนงานของโปรเจกต์ (Empirical Comparison)

| มิติการออกแบบ | ข้อค้นพบจริงจากงานวิจัย | แผนงานเดิมใน PRD | การปรับปรุงตามหลักฐาน (Actionable Update) |
| :--- | :--- | :--- | :--- |
| **1. Data Mix ในชุดเทรน** | หากเทรนเฉพาะประโยคที่มี Error โมเดลจะ Overcorrect อย่างรุนแรง ต้องมี Clean Text 20–30% (เปเปอร์ 3) | มีเฉพาะการฉีด Noise 5–25% ไม่มี Clean Text ปนเลย (0%) | **ใส่ Clean Text 25% (12,500 คู่)** ใน Train Set 50k คู่ (Target == Source) |
| **2. ความเร็วบน CPU (2 vCPU)** | ByT5 เป็น Autoregressive ถอดรหัส 300 ไบต์ บน 2 vCPU ใช้เวลา 150–250 ms (CTranslate2 INT8) | อ้างอิง SLA เดิม $\le 45\text{ ms}$ บน 2 vCPU (เป็นไปไม่ได้ทางฟิสิกส์) | **แยกเป็น Dual Profile:**<br>• ByT5 CTranslate2: 150–250 ms (Batch/Backend)<br>• Char-Tagger: $<20\text{ ms}$ (Real-time Edge) |
| **3. เมทริกซ์การวัดผล** | WER ล้มเหลวในภาษาที่ไม่มีเว้นวรรคเพราะ Tokenizer เลื่อนตำแหน่งตาม Noise (เปเปอร์ 4, 5) | ใช้ WER ผ่าน PyThaiNLP `newmm` | **ตัด WER ออก** ใช้ CER + Diacritic F1 + Overcorrection Rate ($\le 2.0\%$) |
| **4. ความปลอดภัยของตัวเลขการเงิน** | โมเดล Generative เสี่ยงเดาตัวเลขผิด (Hallucination) ในงานเอกสาร (เปเปอร์ 8) | กำหนด DPR $\ge 99.8\%$ | **บังคับใช้ Hard Regex Guard** ใน Stage 1 ล็อกตัวเลขเป็น `<NUM_x>` ก่อนส่งเข้าโมเดล |
| **5. ฟอนต์ไม่มีหัว (Loopless)** | เอกสารสมัยใหม่และใบเสร็จใช้ฟอนต์ไม่มีหัว ซึ่งเกิดคู่สับสนต่างจากปกติ (เปเปอร์ 4) | มีเฉพาะคู่สับสนฟอนต์มีหัวทั่วไป | **เพิ่มคู่สับสน Loopless:** `น <-> u`, `ม <-> w`, `ร <-> s`, `ก <-> ภ` ลงใน Noise Matrix |

---

## 3. สิ่งที่รับเข้ามาปรับใช้ VS สิ่งที่ปฏิเสธไม่นำมาใช้

### ✅ สิ่งที่รับเข้ามาปรับใช้ (Adopted Specifications)
1. **Identity Mapping 25%:** ป้องกันปัญหาโมเดลแก้คำที่ถูกอยู่แล้ว
2. **Noise Bins 3 ระดับ:** จำลองระดับ Error เป็น 5%, 15%, และ 25% CER
3. **Overcorrection Rate Metric:** กำหนดเกณฑ์ $\text{OR} \le 2.0\%$ ในชุดประเมินผล
4. **ThaiOCRBench Integration:** นำชุดทดสอบจริงระดับบรรทัดมาใช้เป็น OOD Blind Test Set (Tier 3)
5. **Hard Regex Number Guard:** รับประกันตัวเลขการเงินไม่ถูกเปลี่ยนแปลง

### ❌ สิ่งที่ปฏิเสธไม่นำมาใช้ (Rejected Practices & Rationale)
1. **ตัดเทคนิค Test-Time Adaptation (SCN-TTA) จากเปเปอร์ 7:**  
   *เหตุผล:* ซับซ้อนและกิน Compute สูงเกินไป ต้องรัน Optimization ซ้ำขณะ Inference ซึ่งไม่เหมาะกับสภาพแวดล้อม Production
2. **ตัดการสร้างชุดข้อมูล 200 ล้านคู่ จากเปเปอร์ 6:**  
   *เหตุผล:* เกินขอบเขตของ Free Compute (Kaggle T4 จำกัด 3.5 ชม./รอบ) ใช้ชุดคุณภาพสูง 50,000 คู่เพียงพอต่อการลู่เข้า
3. **ตัดการใช้ Large Language Model (LLM) ใน Production จากเปเปอร์ 8:**  
   *เหตุผล:* ช้าเกินไป มีค่าใช้จ่าย API และเสี่ยงต่อการเกิด Hallucination ในตัวเลขการเงิน
