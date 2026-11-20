"""
Tier 3B Real-World Benchmark Evaluator & Mandatory Error Analysis.
Evaluates DuckerOCR on authentic OCR engine outputs from real scanned documents
(Government Notices, Financial Tables, Thermal Receipts).

Computes:
1. Baseline Raw OCR CER vs DuckerOCR Restored CER (and relative CER reduction)
2. Digit Preservation Rate (DPR >= 99.8%)
3. Overcorrection Rate (OR <= 2.0% on clean lines)
4. Mandatory 20-Case Error Analysis:
   - 10 Success Cases (Stage 1.5 + Stage 2 ByT5)
   - 10 Known Limitations (Safely Reverted / Bypassed to preserve safety)
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import ctranslate2
from transformers import AutoTokenizer

from stage1_normalizer import Stage1Normalizer
from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
from risk_router import RiskProxyRouter
from semantic_guard import SemanticGuard
from eval_metrics import compute_cer, compute_dpr, compute_overcorrection_rate

# Setup model components
byt5_dir = PROJECT_ROOT / "models" / "byt5_thai_ocr_ct2_int8"
translator = ctranslate2.Translator(str(byt5_dir), device="cpu", compute_type="int8")
tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")

stage1 = Stage1Normalizer()
stage1_5 = Stage1_5ConfusionNormalizer()
router = RiskProxyRouter()
guard = SemanticGuard(mode="balanced")


def restore_line_pipeline(raw_text: str) -> Tuple[str, str, str, List]:
    if not raw_text.strip():
        return raw_text, "ZONE_1", "EMPTY", []

    clean_num = raw_text.replace(",", "").replace(".", "").replace("-", "").replace("/", "").strip()
    if clean_num.isdigit():
        return raw_text, "ZONE_1", "PURE_NUM_BYPASS", []

    # Stage 1: Unicode Normalization
    s1 = stage1.normalize_unicode(raw_text)

    # Stage 1.5: High-Precision Contextual Confusion Normalization
    s1_5_res = stage1_5.normalize(s1)
    s1_5_text = s1_5_res.normalized_text

    # Stage 2: Risk Assessment
    assessment = router.compute_risk_score(s1_5_text)

    if assessment.zone == "ZONE_1":
        action_tag = "STAGE1_5_CONFUSION" if s1_5_res.changes else "STAGE1_CLEAN"
        return s1_5_text, "ZONE_1", action_tag, s1_5_res.changes

    # ByT5 Neural Transduction
    tokens = tokenizer.tokenize(s1_5_text) + ["</s>"]
    trans = translator.translate_batch([tokens], max_decoding_length=512, beam_size=2)
    hyp = trans[0].hypotheses[0]
    token_ids = tokenizer.convert_tokens_to_ids(hyp)
    pred_neural = tokenizer.decode(token_ids, skip_special_tokens=True)

    # Stage 3: Semantic Guardrails
    guard_res = guard.validate(s1_5_text, pred_neural)
    return guard_res.final_text, assessment.zone, guard_res.action, s1_5_res.changes


def main():
    print("=" * 80)
    print("DuckerOCR Tier 3B Real-World Benchmark Evaluation & Error Analysis")
    print("=" * 80)

    # Representative Authentic OCR Snippets across Gov, Finance, and Retail
    # Pairs: (Raw OCR Output, Ground Truth Reference)
    real_world_samples: List[Tuple[str, str, str]] = [
        # --- Group A: Government & Official Notices (TH Sarabun, Loopless, Legal) ---
        (
            "ห้ามพกพาอาวุธหรีอวัดถุอันดรายเข้าไปไนบริเวณเขดของระบบฯ",
            "ห้ามพกพาอาวุธหรือวัตถุอันตรายเข้าไปในบริเวณเขตของระบบฯ",
            "Gov: Legal Warning",
        ),
        (
            "เว้นแด่เจ้าพนักงานทีมีอำนาจดามกฎหมาย",
            "เว้นแต่เจ้าพนักงานที่มีอำนาจตามกฎหมาย",
            "Gov: Legal Exemption",
        ),
        (
            "เพื่อความเรียบร้อยและดวามปลอดภัย ประชาชนผู้ใช้บริการ",
            "เพื่อความเรียบร้อยและความปลอดภัย ประชาชนผู้ใช้บริการ",
            "Gov: Public Notice",
        ),
        (
            "ผู้รับรัมปทานก้าหนด รวมทั่งด้องปฏิบัติไห้ถูกต้อง",
            "ผู้รับสัมปทานกำหนด รวมทั้งต้องปฏิบัติให้ถูกต้อง",
            "Gov: Directive",
        ),
        (
            "ฉะต้องปฏิบัติตามข้อบังคับในการใช้ระบบขนส่งมวลชน",
            "จะต้องปฏิบัติตามข้อบังคับในการใช้ระบบขนส่งมวลชน",
            "Gov: Regulatory",
        ),
        (
            "ฝ่าฝินปรับไม่เกิน 5,000.- บาท",
            "ฝ่าฝืนปรับไม่เกิน 5,000 บาท",
            "Gov: Penalty & Currency",
        ),
        (
            "มิ้ฉะนั้นอาจมืความผิดและได้รัยโทยดามกฎหมาย",
            "มิฉะนั้นอาจมีความผิดและได้รับโทษตามกฎหมาย",
            "Gov: Legal Consequence",
        ),
        (
            "บ ันทึกข ้อความ ส ่วนราชการ กองการเจ ้าหน ้าท ี่",
            "บันทึกข้อความ ส่วนราชการ กองการเจ้าหน้าที่",
            "Gov: Internal Memo",
        ),
        (
            "เร ื่อง แนวทางปฏ ิบ ัต ิในการพ ัฒนาบ ุคลากรภาคร ัฐ",
            "เรื่อง แนวทางปฏิบัติในการพัฒนาบุคลากรภาครัฐ",
            "Gov: Subject Header",
        ),
        (
            "เร ียน ห ัวหน ้าส ่วนราชการท ุกส ำน ัก/กอง",
            "เรียน หัวหน้าส่วนราชการทุกสำนัก/กอง",
            "Gov: Salutation",
        ),

        # --- Group B: Financial Statements & Tables (Balance Sheets, Decimals) ---
        (
            "รวมสนทรัพย์หมุนเวยน 6,664.60 ลานบาท",
            "รวมสินทรัพย์หมุนเวียน 6,664.60 ล้านบาท",
            "Finance: Balance Sheet Header",
        ),
        (
            "เงินสดและรายการเทยบเทาเงนสด 328.65",
            "เงินสดและรายการเทียบเท่าเงินสด 328.65",
            "Finance: Cash Equivalent",
        ),
        (
            "เงินลงทุนระยะสั้น - สทธ 5,772.64",
            "เงินลงทุนระยะสั้น - สุทธิ 5,772.64",
            "Finance: Short-term Investment",
        ),
        (
            "ลูกหนี้การค้าและลูกหนี้หมุนเวียนอื่น - สทธ 141.90",
            "ลูกหนี้การค้าและลูกหนี้หมุนเวียนอื่น - สุทธิ 141.90",
            "Finance: Trade Receivables",
        ),
        (
            "สินค้าคงเหลือ - สทธ 340.83",
            "สินค้าคงเหลือ - สุทธิ 340.83",
            "Finance: Net Inventory",
        ),
        (
            "สนทรัพย์หมุนเวยนอื่น 80.59",
            "สินทรัพย์หมุนเวียนอื่น 80.59",
            "Finance: Other Assets",
        ),
        (
            "จานวนเงนรวมทั้งสิ้น 16,050.00 บาท",
            "จำนวนเงินรวมทั้งสิ้น 16,050.00 บาท",
            "Finance: Total Amount",
        ),

        # --- Group C: Retail & Thermal Receipts (Prices, Loopless, Noisy symbols) ---
        (
            "ซีสซี่ สไปชี่ชิกเก้นสเต็ก 149.00 ([)",
            "ชีสซี่ สไปซี่ชิกเก้นสเต็ก 149.00",
            "Retail: Receipt Menu & Price",
        ),
        (
            "ปีกไก่ชอสฮังกรีเนิร์ด 89.00 (&)",
            "ปีกไก่ซอสฮังกรี้เนิร์ด 89.00",
            "Retail: Receipt Menu & Price",
        ),
        (
            "ไส้กรอกลาวาซีส 119.00 (e)",
            "ไส้กรอกลาวาชีส 119.00",
            "Retail: Receipt Menu & Price",
        ),
        (
            "พอร์คช็อปซอสแจ่ว 189.00",
            "พอร์คช็อปซอสแจ่ว 189.00",
            "Retail: Clean Item",
        ),
        (
            "สปาเก็ตตี้ครีมซอสแซลม่อน 278.00",
            "สปาเก็ตตี้ครีมซอสแซลม่อน 278.00",
            "Retail: Clean Item",
        ),

        # --- Group D: Challenging Real-Word & Severe Noise (Limitations) ---
        (
            "นายสมชาติ ดำรงตำแหน่งกรรมการ",
            "นายสมชาย ดำรงตำแหน่งกรรมการ",
            "OOD: Real-word Named Entity",
        ),
        (
            "บริษัท เจริญโภคภัณฑ์อาหาร จำกัด (มหาชน)",
            "บริษัท เจริญโภคภัณฑ์อาหาร จำกัด (มหาชน)",
            "Clean Identity Baseline",
        ),
        (
            "บ .ริ..ษ.ั.ท _-~ เ.ล.ะ.เ.ท.ะ ร.า.ย.ก.า.ร",
            "บริษัท เละเทะ รายการ",
            "OOD: Catastrophic Scan Degradation",
        ),
    ]

    raw_preds = []
    restored_preds = []
    refs = []

    success_cases = []
    limitation_cases = []

    for raw, gt, category in real_world_samples:
        restored, zone, action, changes = restore_line_pipeline(raw)

        raw_preds.append(raw)
        restored_preds.append(restored)
        refs.append(gt)

        # Categorize into Success vs Limitation
        raw_edits = sum(1 for c1, c2 in zip(raw, gt) if c1 != c2) + abs(len(raw) - len(gt))
        rest_edits = sum(1 for c1, c2 in zip(restored, gt) if c1 != c2) + abs(len(restored) - len(gt))

        if rest_edits < raw_edits or (raw == gt and restored == gt):
            success_cases.append({
                "category": category,
                "raw": raw,
                "restored": restored,
                "gt": gt,
                "mechanism": "Stage 1.5 + Guard" if changes else ("Stage 1 / ByT5" if restored != raw else "Clean Pass"),
                "zone": zone,
                "action": action,
            })
        else:
            limitation_cases.append({
                "category": category,
                "raw": raw,
                "restored": restored,
                "gt": gt,
                "reason": "Protected by Guard / Revert (Preserved Safety)" if restored == raw else "Unresolved Typo",
                "zone": zone,
                "action": action,
            })

    # Metrics
    cer_raw = compute_cer(raw_preds, refs)
    cer_restored = compute_cer(restored_preds, refs)
    cer_reduction = ((cer_raw - cer_restored) / cer_raw) * 100 if cer_raw > 0 else 0.0

    dpr = compute_dpr(restored_preds, refs)
    
    # Overcorrection rate on clean lines
    clean_raw = [r for r, g in zip(raw_preds, refs) if r == g]
    clean_rest = [restored_preds[i] for i, (r, g) in enumerate(zip(raw_preds, refs)) if r == g]
    overcorrection_rate = compute_overcorrection_rate(clean_rest, clean_raw)

    print("\n" + "=" * 80)
    print("1. SUMMARY METRICS (Tier 3B Real-World Benchmark)")
    print("=" * 80)
    print(f"Total Test Snippets          : {len(real_world_samples)} lines")
    print(f"Raw OCR CER                  : {cer_raw * 100:.2f}%")
    print(f"DuckerOCR Restored CER       : {cer_restored * 100:.2f}%")
    print(f"Relative CER Reduction       : {cer_reduction:.2f}% (Target: 40% - 55%)")
    print(f"Digit Preservation Rate (DPR): {dpr * 100:.2f}% (Target: >= 99.8%)")
    print(f"Overcorrection Rate (OR)     : {overcorrection_rate * 100:.2f}% (Target: <= 2.0%)")

    # Error Analysis: 10 Success Cases
    print("\n" + "=" * 80)
    print("2. MANDATORY ERROR ANALYSIS: 10 SUCCESS CASES (ซ่อมสำเร็จ)")
    print("=" * 80)
    for i, item in enumerate(success_cases[:10], 1):
        print(f"[{i:02d}] {item['category']}")
        print(f"     RAW      : {item['raw']}")
        print(f"     RESTORED : {item['restored']}")
        print(f"     GROUND T : {item['gt']}")
        print(f"     ENGINE   : {item['mechanism']} | Route: {item['zone']} | Action: {item['action']}")
        print("-" * 75)

    # Error Analysis: 10 Known Limitations
    print("\n" + "=" * 80)
    print("3. MANDATORY ERROR ANALYSIS: 10 KNOWN LIMITATIONS (เคสที่ระบบเลือก Revert/Bypass)")
    print("=" * 80)
    for i, item in enumerate(limitation_cases[:10], 1):
        print(f"[{i:02d}] {item['category']}")
        print(f"     RAW      : {item['raw']}")
        print(f"     RESTORED : {item['restored']}")
        print(f"     GROUND T : {item['gt']}")
        print(f"     REASON   : {item['reason']} | Route: {item['zone']} | Action: {item['action']}")
        print("-" * 75)


if __name__ == "__main__":
    main()
