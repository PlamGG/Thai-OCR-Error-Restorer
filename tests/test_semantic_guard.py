"""
Unit tests for Semantic Guard & Edit Radius Restriction
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from semantic_guard import SemanticGuard


def test_clean_input_passes_guard():
    guard = SemanticGuard()
    text = "บริษัท เจริญก้าวหน้า จำกัด"
    res = guard.validate(text, text)
    assert res.passed is True
    assert res.action == "ACCEPT"
    assert res.final_text == text


def test_minor_ocr_correction_passes_guard():
    guard = SemanticGuard()
    orig = "บ้าu และ ที่ดิว"
    prop = "บ้าน และ ที่ดิน"
    res = guard.validate(orig, prop)
    assert res.passed is True
    assert res.action == "ACCEPT"
    assert res.final_text == prop


def test_excessive_paraphrase_reverted():
    guard = SemanticGuard()
    orig = "ใบเสร็จรับเงิน สำหรับการชำระเงิน"
    # Overly drastic rewrite
    prop = "เอกสารการเงินของทางบริษัทสำหรับการจ่ายเงินกู้ยืม"
    res = guard.validate(orig, prop)
    assert res.passed is False
    assert res.action == "REVERT_STAGE1"
    # Must revert back to original
    assert res.final_text == orig
    assert any("SENTENCE_EDIT_RATIO_EXCEEDED" in v for v in res.violations)


def test_polarity_shift_inversion_reverted():
    guard = SemanticGuard(enable_polarity_guard=True)
    orig = "ยอดหนี้ ค้างชำระ ประจำเดือน"
    # Model dropped "ค้างชำระ" or changed to "ชำระแล้ว"
    prop = "ยอดหนี้ ชำระแล้ว ประจำเดือน"
    res = guard.validate(orig, prop)
    assert res.passed is False
    assert res.action == "REVERT_STAGE1"
    assert res.final_text == orig
    assert "POLARITY_KEYWORD_SHIFT_DETECTED" in res.violations


def test_short_word_edit_tolerance():
    guard = SemanticGuard()
    # 3-char word with broken sara-am: ก + ํ + า -> กำ
    orig = "ก\u0E4D\u0E32ไร"
    prop = "กำไร"
    res = guard.validate(orig, prop)
    # Should be accepted under max(2, ...) adaptive rule
    assert res.passed is True
    assert res.action == "ACCEPT"


def test_numeric_token_preservation_guard():
    guard = SemanticGuard()
    orig = "ยอดรวมทั้งสิ้น <NUM_0> บาท และภาษี <NUM_1> บาท"
    
    # 1. Model dropped one token
    prop_dropped = "ยอดรวมทั้งสิ้น <NUM_0> บาท และภาษี บาท"
    res1 = guard.validate(orig, prop_dropped)
    assert res1.passed is False
    assert res1.action == "REVERT_STAGE1"
    assert "NUMERIC_TOKEN_CORRUPTED_OR_LOST" in res1.violations
    assert res1.final_text == orig

    # 2. Model mutated token (e.g. <NUM_0> to <NUM_O>)
    prop_mutated = "ยอดรวมทั้งสิ้น <NUM_O> บาท และภาษี <NUM_1> บาท"
    res2 = guard.validate(orig, prop_mutated)
    assert res2.passed is False
    assert res2.action == "REVERT_STAGE1"
    assert "NUMERIC_TOKEN_CORRUPTED_OR_LOST" in res2.violations

    # 3. Model preserved all tokens
    prop_valid = "ยอดรวมทั้งสิ้น <NUM_0> บาท และภาษี <NUM_1> บาท"
    res3 = guard.validate(orig, prop_valid)
    assert res3.passed is True
    assert res3.action == "ACCEPT"

    # 4. Model hallucinated token when original had no tokens
    orig_no_tokens = "ข้อความไม่มีตัวเลขและไม่มีแท็ก"
    prop_hallucinated = "ข้อความไม่มีตัวเลขและไม่มีแท็ก <NUM_0>"
    res4 = guard.validate(orig_no_tokens, prop_hallucinated)
    assert res4.passed is False
    assert res4.action == "REVERT_STAGE1"
    assert "NUMERIC_TOKEN_CORRUPTED_OR_LOST" in res4.violations
    assert res4.final_text == orig_no_tokens
