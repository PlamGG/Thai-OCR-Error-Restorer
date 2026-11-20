"""
Unit tests for Stage 1.5 Contextual Confusion Normalizer.
Enforces:
1. Strict protection against substring collisions (ไนโตรเจน, ไนลอน, สไนเปอร์, สิทธิบัตร).
2. Accurate contextual restoration on authentic OCR phonetic/visual confusion pairs.
3. Proper change logging with type='deterministic_confusion'.
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer


def test_substring_collision_protection_preserves_valid_words():
    normalizer = Stage1_5ConfusionNormalizer()

    # Must NEVER mutate valid words starting with ไน or containing สิทธิ
    protected_cases = [
        "ไนโตรเจนเหลวมีจุดเดือดต่ำ",
        "เสื้อผลิตจากผ้าไนลอนแท้",
        "ทหารหน่วยสไนเปอร์ประจำการ",
        "การยื่นคำขอสิทธิบัตรการประดิษฐ์",
        "เคารพสิทธิมนุษยชน",
        "สถิตอยู่ในใจประชาชน",
        "รายงานสถิติประจำปี",
    ]

    for text in protected_cases:
        res = normalizer.normalize(text)
        assert res.normalized_text == text, f"Protected text was altered: '{text}' -> '{res.normalized_text}'"
        assert len(res.changes) == 0, f"Expected 0 changes on protected text, got: {res.changes}"


def test_contextual_nai_and_khet_correction():
    normalizer = Stage1_5ConfusionNormalizer()

    # 1. Location / prepositional 'ไน' and 'เขด'
    text1 = "ห้ามพกพาอาวุธเข้าไปไนบริเวณเขดของระบบ"
    res1 = normalizer.normalize(text1)
    assert res1.normalized_text == "ห้ามพกพาอาวุธเข้าไปในบริเวณเขตของระบบ"
    assert any("ไน" in c.original and "ใน" in c.replacement for c in res1.changes)
    assert any("เขด" in c.original and "เขต" in c.replacement for c in res1.changes)

    # 2. Isolated 'ไน' in date/event context
    text2 = "ประชุมไนวันที่ 15 มกราคม"
    res2 = normalizer.normalize(text2)
    assert "ในวันที่" in res2.normalized_text


def test_legal_and_government_terms_restoration():
    normalizer = Stage1_5ConfusionNormalizer()

    text = "ห้ามพกพาอาวุธหรีอวัดถุอันดราย เว้นแด่เจ้าพนักงาน ดวามปลอดภัย ฉะต้องปฏิบัติ ผู้รับรัมปทาน ฝ่าฝิน"
    res = normalizer.normalize(text)
    
    assert "อาวุธหรือวัตถุอันตราย" in res.normalized_text
    assert "เว้นแต่" in res.normalized_text
    assert "ความปลอดภัย" in res.normalized_text
    assert "จะต้อง" in res.normalized_text
    assert "ผู้รับสัมปทาน" in res.normalized_text
    assert "ฝ่าฝืน" in res.normalized_text


def test_accounting_and_financial_terms_restoration():
    normalizer = Stage1_5ConfusionNormalizer()

    table_line = "รวมสนทรัพย์หมุนเวยน จานวนเงน 500 ลานบาท เทยบเทา เงินสด - สทธ"
    res = normalizer.normalize(table_line)
    
    assert "รวมสินทรัพย์หมุนเวียน" in res.normalized_text
    assert "จำนวนเงิน" in res.normalized_text
    assert "ล้านบาท" in res.normalized_text
    assert "เทียบเท่า" in res.normalized_text
    assert "สุทธิ" in res.normalized_text


def test_structured_change_logging():
    normalizer = Stage1_5ConfusionNormalizer()

    res = normalizer.normalize("วัดถุอันดราย")
    assert len(res.changes) > 0
    change = res.changes[0]
    assert change.type == "deterministic_confusion"
    assert change.rule_name == "compound_watthu_antarai"
    assert change.original == "วัดถุอันดราย"
    assert change.replacement == "วัตถุอันตราย"
