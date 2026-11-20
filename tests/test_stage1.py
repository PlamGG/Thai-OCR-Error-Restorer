"""
Unit tests for Stage 1 Normalizer & Hard Regex Guard
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from stage1_normalizer import Stage1Normalizer


def test_empty_string():
    normalizer = Stage1Normalizer()
    res = normalizer.process("")
    assert res.normalized_text == ""
    assert res.masked_text == ""
    assert res.number_mapping == {}


def test_double_sara_e_merge():
    normalizer = Stage1Normalizer()
    # \u0e40\u0e40 (เ + เ) -> \u0e41 (แ)
    corrupted = "เเม่เเละเเกะ"
    res = normalizer.process(corrupted)
    assert res.normalized_text == "แม่และแกะ"


def test_sara_am_split_merge():
    normalizer = Stage1Normalizer()
    # ก + ํ + า -> กำ
    corrupted = "ก\u0E4D\u0E32ไร"
    res = normalizer.process(corrupted)
    assert res.normalized_text == "กำไร"


def test_tone_before_vowel_reordering():
    normalizer = Stage1Normalizer()
    # ท + ่ + ี (Mai Ek before Sara Ii) -> ท + ี + ่ (ที่)
    corrupted = "\u0E17\u0E48\u0E35"
    res = normalizer.process(corrupted)
    assert res.normalized_text == "ที่"


def test_financial_number_guard_masking_and_unmasking():
    normalizer = Stage1Normalizer(enable_number_guard=True)
    raw_text = "บริษัท เอบีซี จำกัด ยอดสุทธิ 1,040.50 บาท เลขผู้เสียภาษี 0105558123456"
    res = normalizer.process(raw_text)

    # Check that numbers were masked
    assert "<NUM_0>" in res.masked_text
    assert "<NUM_1>" in res.masked_text
    assert res.number_mapping["<NUM_0>"] == "1,040.50"
    assert res.number_mapping["<NUM_1>"] == "0105558123456"

    # Simulate model inference preserving the token
    simulated_model_output = res.masked_text  # Model preserves <NUM_0>, <NUM_1>
    restored_text = Stage1Normalizer.unmask_numbers(simulated_model_output, res.number_mapping)

    # Must match original numbers exactly
    assert "1,040.50" in restored_text
    assert "0105558123456" in restored_text
    assert restored_text == raw_text


def test_unspaced_thai_number_guard():
    normalizer = Stage1Normalizer(enable_number_guard=True)
    # Unspaced Thai characters surrounding numbers
    unspaced_text = "ยอดเงิน1,000.50บาทรวมภาษี7%เป็น1,070.54บาท"
    res = normalizer.process(unspaced_text)
    assert "<NUM_0>" in res.masked_text
    assert "<NUM_1>" in res.masked_text
    assert "<NUM_2>" in res.masked_text
    assert res.number_mapping["<NUM_0>"] == "1,000.50"
    assert res.number_mapping["<NUM_1>"] == "7"
    assert res.number_mapping["<NUM_2>"] == "1,070.54"
    restored = Stage1Normalizer.unmask_numbers(res.masked_text, res.number_mapping)
    assert restored == unspaced_text


def test_alphanumeric_confusion_fix_before_mask():
    normalizer = Stage1Normalizer(enable_number_guard=True)
    # OCR corrupted "1,000" to "1,O00" or "5O0"
    raw_text = "ยอดเงิน 1,O00 บาท และมัดจำ 5O0.00 บาท"
    res = normalizer.process(raw_text)
    # The pre-masking should fix 1,O00 -> 1,000 and 5O0 -> 500
    assert res.normalized_text == "ยอดเงิน 1,000 บาท และมัดจำ 500.00 บาท"
    assert res.number_mapping["<NUM_0>"] == "1,000"
    assert res.number_mapping["<NUM_1>"] == "500.00"
    restored = Stage1Normalizer.unmask_numbers(res.masked_text, res.number_mapping)
    assert restored == "ยอดเงิน 1,000 บาท และมัดจำ 500.00 บาท"


def test_latency_under_threshold():
    import time
    normalizer = Stage1Normalizer()
    sample = "ใบเสร็จรับเงิน/ใบกำกับภาษี บริษัท สยามพัฒนา จำกัด ยอดเงิน 125,000.00 บาท"

    start = time.perf_counter()
    iterations = 1000
    for _ in range(iterations):
        normalizer.process(sample)
    duration_per_line_ms = ((time.perf_counter() - start) / iterations) * 1000

    # Must be faster than 0.2 ms per line
    assert duration_per_line_ms < 0.2, f"Latency too slow: {duration_per_line_ms:.4f} ms"
