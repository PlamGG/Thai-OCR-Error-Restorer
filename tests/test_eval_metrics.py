"""
Unit tests for Evaluation Metrics: CER, DPR, OR, Diacritic F1, Wilson CI, Cluster Bootstrap
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from eval_metrics import (
    compute_cer,
    compute_relative_cer_reduction,
    compute_dpr,
    compute_overcorrection_rate,
    compute_diacritic_f1,
    compute_wilson_score_interval,
    cluster_bootstrap_ci,
    paired_cluster_bootstrap_ci,
)


def test_cer_calculation():
    refs = ["บริษัทจำกัด"]
    preds = ["บริษัทจำก้ด"]  # 1 substitution ('ั' instead of 'ั' or vowel change)
    cer = compute_cer(preds, refs)
    assert 0.0 < cer < 0.25


def test_cer_whitespace_policies():
    refs = ["บริษัท จำกัด"]
    preds = ["บริษัทจำกัด"]  # missing 1 space
    cer_preserved = compute_cer(preds, refs, strip_whitespace=False)
    cer_stripped = compute_cer(preds, refs, strip_whitespace=True)
    assert cer_preserved > 0.0
    assert cer_stripped == 0.0


def test_relative_cer_reduction():
    refs = ["บริษัท ทดสอบ จำกัด มหาชน"]
    raws = ["บรีษัท ทดสอบ จำก้ด มหาชน"]      # 2 errors
    restored = ["บริษัท ทดสอบ จำก้ด มหาชน"]  # 1 error fixed, 1 remaining
    reduction = compute_relative_cer_reduction(raws, restored, refs)
    assert round(reduction, 2) == 50.0

    # Boundary case: zero raw edits
    clean_raws = ["บริษัทจำกัด"]
    clean_res = ["บริษัทจำกัด"]
    clean_refs = ["บริษัทจำกัด"]
    assert compute_relative_cer_reduction(clean_raws, clean_res, clean_refs) == 0.0


def test_dpr_calculation():
    refs = ["ยอดเงิน 1,500 บาท และภาษี 105.00 บาท"]
    # Model preserved 1,500 but corrupted 105.00 to 100.00
    preds = ["ยอดเงิน 1,500 บาท และภาษี 100.00 บาท"]
    dpr = compute_dpr(preds, refs)
    assert dpr == 0.5  # 1 out of 2 numbers preserved


def test_dpr_duplicate_numbers_multiset():
    # Two instances of 100 in ref, but prediction only preserved one 100
    refs = ["รายการแรก 100 บาท รายการสอง 100 บาท"]
    preds = ["รายการแรก 100 บาท รายการสอง 200 บาท"]
    dpr = compute_dpr(preds, refs)
    assert dpr == 0.5  # Exactly 1 out of 2 preserved, not 1.0!


def test_dpr_alphanumeric_decimal_alignment():
    # OCR typo 'o.015' successfully restored to numeric '0.015'
    refs = ["เวลา o.015 นาที และอัตรา o.69 %"]
    preds = ["เวลา 0.015 นาที และอัตรา 0.69 %"]
    dpr = compute_dpr(preds, refs)
    assert dpr == 1.0


def test_overcorrection_rate():
    cleans = [
        "บริษัท ทดสอบ หนึ่ง จำกัด",
        "บริษัท ทดสอบ สอง จำกัด",
        "บริษัท ทดสอบ สาม จำกัด",
        "บริษัท ทดสอบ สี่ จำกัด",
    ]
    # Model modified 1 out of 4 clean inputs
    preds = [
        "บริษัท ทดสอบ หนึ่ง จำกัด",
        "บริษัท ทดสอบ สอง จำกัด",
        "บริษัท ทดสอบ สาม จำกัด",
        "บริษัท ทดสอบ สี่จำกัด",  # Altered spacing
    ]
    rate = compute_overcorrection_rate(preds, cleans)
    assert rate == 0.25


def test_diacritic_f1_perfect_match():
    refs = ["ที่นี่มีน้ำใจ"]
    preds = ["ที่นี่มีน้ำใจ"]
    metrics = compute_diacritic_f1(preds, refs)
    assert metrics["f1"] == 1.0
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0


def test_diacritic_f1_imperfect_match():
    refs = ["ที่นี่มีน้ำใจ"]
    # Model dropped 1 Sara Ii diacritic from 'ที่' -> 'ท่'
    preds = ["ท่นี่มีน้ำใจ"]
    metrics = compute_diacritic_f1(preds, refs)
    assert metrics["precision"] == 1.0
    assert round(metrics["recall"], 4) == 0.8333
    assert round(metrics["f1"], 4) == 0.9091


def test_wilson_score_interval():
    # 0 successes out of 100 (e.g. 0% Overcorrection)
    lower, upper = compute_wilson_score_interval(0, 100, confidence=0.95)
    assert lower == 0.0
    assert 0.03 < upper < 0.04  # ~0.0362

    # 100 successes out of 100 (e.g. 100% DPR)
    lower, upper = compute_wilson_score_interval(100, 100, confidence=0.95)
    assert 0.96 < lower < 0.97  # ~0.9638
    assert upper == 1.0

    # 50 out of 100
    lower, upper = compute_wilson_score_interval(50, 100, confidence=0.95)
    assert 0.40 < lower < 0.41
    assert 0.59 < upper < 0.60

    # Total = 0
    assert compute_wilson_score_interval(0, 0) == (0.0, 0.0)


def test_cluster_bootstrap_ci():
    # 3 docs: (raw, restored, ref)
    doc1 = [("บรีษัท", "บริษัท", "บริษัท")]  # 1 edit -> 0 edits (100% red)
    doc2 = [("ทดสอบบ", "ทดสอบ", "ทดสอบ")]  # 1 edit -> 0 edits (100% red)
    doc3 = [("จำก้ด", "จำกัด", "จำกัด")]    # 1 edit -> 0 edits (100% red)
    records = [doc1, doc2, doc3]

    res = cluster_bootstrap_ci(records, n_resamples=500, seed=42)
    assert res["point_estimate"] == 100.0
    assert res["ci_lower"] == 100.0
    assert res["ci_upper"] == 100.0


def test_paired_cluster_bootstrap_ci():
    # 3 docs: (pred_A, pred_1_5, ref)
    # Config A fixes error, Config 1.5 leaves error
    doc1 = [("บริษัท", "บรีษัท", "บริษัท")]
    doc2 = [("ทดสอบ", "ทดสอบบ", "ทดสอบ")]
    doc3 = [("จำกัด", "จำก้ด", "จำกัด")]
    records = [doc1, doc2, doc3]

    res = paired_cluster_bootstrap_ci(records, n_resamples=500, seed=42)
    assert res["point_estimate"] == 100.0
    assert res["ci_lower"] == 100.0
    assert res["ci_upper"] == 100.0
