"""
Unit tests for Remediation & Improvement:
- Trailing word truncation recovery in SemanticGuard
- OOV & Typo routing to Zone 2 in RiskProxyRouter
- Balanced mode edit tolerance in SemanticGuard
- Currency punctuation handling in Stage1Normalizer
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from stage1_normalizer import Stage1Normalizer
from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
from risk_router import RiskProxyRouter
from semantic_guard import SemanticGuard


def test_trailing_currency_truncation_recovery():
    guard = SemanticGuard(mode="balanced")
    
    # 1. Truncated บาท -> บา
    orig1 = "ฝ่าฝืนปรับไม่เกิน 5,000.- บาท"
    prop1 = "ฝ่าฝืนปรับไม่เกิน 5,000 บา"
    res1 = guard.validate(orig1, prop1)
    assert res1.final_text.endswith("บาท"), f"Expected to end with 'บาท', got '{res1.final_text}'"
    assert res1.passed is True
    assert res1.action == "ACCEPT"

    # 2. Truncated ล้านบาท -> ล้านบา
    orig2 = "จำนวนเงินรวม 150 ล้านบาท"
    prop2 = "จำนวนเงินรวม 150 ล้านบา"
    res2 = guard.validate(orig2, prop2)
    assert res2.final_text.endswith("ล้านบาท")
    assert res2.action == "ACCEPT"

    # 3. Truncated unspaced string: ค่าปรับ5,000บาท -> ค่าปรับ5,000บา
    orig3 = "ค่าปรับ5,000บาท"
    prop3 = "ค่าปรับ5,000บา"
    res3 = guard.validate(orig3, prop3)
    assert res3.final_text == "ค่าปรับ5,000บาท"
    assert res3.action == "ACCEPT"


def test_risk_router_routes_subtle_typos_to_zone2():
    router = RiskProxyRouter()
    
    # Text with real OCR typos: เขด, วัดถุ, อันดราย, ไน
    ocr_text = "ห้ามพกพาอาวุธหรีอวัดถุอันดรายเข้าไปไนบริเวณเขดของระบบฯ"
    assessment = router.compute_risk_score(ocr_text)
    
    assert assessment.zone in ["ZONE_2", "ZONE_3"], f"Expected Zone 2/3, got {assessment.zone}"
    assert assessment.risk_score >= 0.15
    assert assessment.action in ["PROCESS_MODEL", "PROCESS_GUARDED"]
    assert assessment.breakdown["d_density"] > 0.0


def test_balanced_mode_allows_moderate_correction():
    # In conservative mode (edit_ratio <= 0.20), a short 12-char sentence with 2 edits
    # ratio = 2/12 = 0.1667 (allowed max(2, ceil(0.20*12)) = 3).
    # In balanced mode (edit_ratio <= 0.35), larger edits are tolerated.
    guard = SemanticGuard(mode="balanced")
    
    orig = "ในเขดของระบบ"
    prop = "ในเขตของระบบ"
    res = guard.validate(orig, prop)
    
    assert res.passed is True
    assert res.final_text == "ในเขตของระบบ"
    assert res.action == "ACCEPT"


def test_stage1_numeric_token_regex_captures_currency_punctuation():
    s1 = Stage1Normalizer()
    
    masked, mapping = s1.mask_numbers("ปรับไม่เกิน 5,000.- บาท หรือ 1,200/- บาท")
    assert "<NUM_0>" in masked
    assert "<NUM_1>" in masked
    assert mapping["<NUM_0>"] == "5,000.-"
    assert mapping["<NUM_1>"] == "1,200/-"
    
    unmasked = s1.unmask_numbers(masked, mapping)
    assert unmasked == "ปรับไม่เกิน 5,000.- บาท หรือ 1,200/- บาท"


def test_bug_fixes_real_world():
    from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
    
    # Bug A: Missing diacritics restored
    s1_5 = Stage1_5ConfusionNormalizer()
    res_a = s1_5.normalize("สินเชือเช่าชือรวมผู้ไ้")
    assert "สินเชื่อ" in res_a.normalized_text
    assert "เช่าซื้อ" in res_a.normalized_text
    assert "ผู้ได้" in res_a.normalized_text
    
    # Bug B: Dead-zone intra-word dots route to ZONE_4
    router = RiskProxyRouter()
    res_b = router.compute_risk_score("กราร.าากลา")
    assert res_b.zone == "ZONE_4"
    assert res_b.action == "BYPASS_DEAD"

    # Bug C: Whitespace before % preserved
    guard = SemanticGuard()
    res_c = guard.validate("๖๔.๔๙ %", "๖๔.๔๙%")
    assert res_c.final_text == "๖๔.๔๙ %"


def test_scale1_exact_fixes():
    # 3. Proper noun prefix space preservation (strictly preserve input spacing)
    s1 = Stage1Normalizer()
    t1 = s1.normalize_unicode("อา เพอ โพ ราราม")
    assert "อำเภอ โพ ราราม" in t1 or "อำเภอ โพธาราม" in t1 or "อำเภอ โพ" in t1

    # Preserve unspaced text as-is to prevent Overcorrection (OR = 0.0%)
    t2 = s1.normalize_unicode("จังหวัดเชียงใหม่")
    assert t2 == "จังหวัดเชียงใหม่"

    # Phinthu OCR noise stripped
    t_phinthu = s1.normalize_unicode("มีนาคม ฺพ.ศ. 2568")
    assert t_phinthu == "มีนาคม พ.ศ. 2568"

    # 4. Decimal letter confusion o/O/d/D -> 0
    t3 = s1.normalize_unicode("แสดงระดับนัยสำคัญที่ o.10 o.o5 และ d.o1 ตามลำดับ")
    assert "0.10" in t3
    assert "0.05" in t3
    assert "0.01" in t3

    # Acronym and glyph confusions
    s1_5 = Stage1_5ConfusionNormalizer()
    assert "พ.ร.บ." in s1_5.normalize("พ.s.บ. คอมพิวเตอร์").normalized_text
    assert "วันพุธ" in s1_5.normalize("วันทุธที่ 7").normalized_text

    # 5. Latin / Equation Guard > 20%
    router = RiskProxyRouter()
    academic_formula = "สมการ (CV = 15.4% >= 10.0%) และ f(x) = y + 2"
    res_eq = router.compute_risk_score(academic_formula)
    assert res_eq.zone == "ZONE_1"
    assert res_eq.action == "BYPASS_CLEAN"
