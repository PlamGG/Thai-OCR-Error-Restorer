"""
Unit Tests for Targeted OCR Restoration Extensions:
- Ghost Spacing Fixer (Defragmentation)
- Natural Spacing Preservation
- Strict Raw Digit Multiset Symmetry
- Markdown Table Syntax & Pipe Guard
- Universal OCR Document Adapter
"""

import sys
from pathlib import Path
import pytest

src_path = str(Path(__file__).parent.parent / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from stage1_normalizer import Stage1Normalizer
from semantic_guard import SemanticGuard
from universal_adapter import OCRDocumentAdapter


def test_ghost_spacing_defragmentation():
    """Verify ghost spaces between base characters/vowels and upper/lower diacritics are removed."""
    norm = Stage1Normalizer()

    # Consonant + Space + Above Diacritic ("ท ี่" -> "ที่")
    assert norm.normalize_unicode("ท ี่") == "ที่"

    # Consonant + Vowel + Space + Tone ("ที ่" -> "ที่")
    assert norm.normalize_unicode("ที ่") == "ที่"

    # Consonant + Space + Below Vowel ("ผ ู้" -> "ผู้")
    assert norm.normalize_unicode("ผ ู้") == "ผู้"


def test_natural_thai_spacing_preservation():
    """Verify natural word/clause spaces in Thai documents are strictly preserved."""
    norm = Stage1Normalizer()

    clause = "บริษัท ตัวอย่างการค้า จำกัด (มหาชน)"
    assert norm.normalize_unicode(clause) == clause

    invoice_line = "ยอดชำระสุทธิ 1,500.00 บาท รวมภาษีมูลค่าเพิ่ม"
    assert norm.normalize_unicode(invoice_line) == invoice_line


def test_raw_digit_symmetry_guard_blocks_mutation():
    """Verify Semantic Guard detects and reverts raw numeric mutations even without masking."""
    guard = SemanticGuard()

    # Legitimate textual correction (Numbers untouched)
    res_valid = guard.validate("บริษ้ท จำกัด 500.00 บาท", "บริษัท จำกัด 500.00 บาท")
    assert res_valid.passed is True
    assert res_valid.final_text == "บริษัท จำกัด 500.00 บาท"

    # Numeric Mutation (500.00 -> 600.00) must be blocked and reverted
    res_mutated = guard.validate("บริษ้ท จำกัด 500.00 บาท", "บริษัท จำกัด 600.00 บาท")
    assert res_mutated.passed is False
    assert res_mutated.action == "REVERT_STAGE1"
    assert "RAW_NUMERIC_TOKEN_MUTATION_DETECTED" in res_mutated.violations
    assert res_mutated.final_text == "บริษ้ท จำกัด 500.00 บาท"


def test_raw_digit_symmetry_guard_blocks_hallucination():
    """Verify Semantic Guard blocks hallucinated invented numbers."""
    guard = SemanticGuard()

    # Invented extra number
    res_hallucinated = guard.validate("ค่าบริการ 100 บาท", "ค่าบริการ 100 บาท ส่วนลด 50")
    assert res_hallucinated.passed is False
    assert "RAW_NUMERIC_TOKEN_MUTATION_DETECTED" in res_hallucinated.violations
    assert res_hallucinated.final_text == "ค่าบริการ 100 บาท"


def test_markdown_table_pipe_guard():
    """Verify Semantic Guard protects table column pipes from deletion."""
    guard = SemanticGuard()

    # Intact table row
    row_orig = "| 1 | บริษ้ท | 500.00 |"
    row_valid = "| 1 | บริษัท | 500.00 |"
    res_valid = guard.validate(row_orig, row_valid)
    assert res_valid.passed is True

    # Pipe deletion (corrupted table syntax)
    row_corrupted = "| 1 บริษ้ท 500.00 |"
    res_corrupted = guard.validate(row_orig, row_corrupted)
    assert res_corrupted.passed is False
    assert "MARKDOWN_TABLE_PIPE_COUNT_MISMATCH" in res_corrupted.violations
    assert res_corrupted.final_text == row_orig


def test_universal_adapter_markdown_document():
    """Verify OCRDocumentAdapter correctly processes Markdown documents preserving layout."""
    adapter = OCRDocumentAdapter()

    sample_md = (
        "# หัวข้อเอกสาร 1\n"
        "- รายการท ี่ 1\n"
        "\n"
        "| ลำดับ | รายการ | จำนวนเงิน |\n"
        "| :--- | :--- | :---: |\n"
        "| 1 | ค่าบริการท ี่ 1 | 1,000.00 |\n"
        "| 2 | บริษ้ท ตัวอย่าง | 500.00 |\n"
    )

    restored = adapter.restore_markdown_document(sample_md)

    # 1. Header preserved
    assert "# หัวข้อเอกสาร 1" in restored
    # 2. Bullet point restored ("ท ี่" -> "ที่")
    assert "- รายการที่ 1" in restored
    # 3. Table pipes intact
    assert "| 1 | ค่าบริการที่ 1 | 1,000.00 |" in restored
    # 4. Table separator untouched
    assert "| :--- | :--- | :---: |" in restored
