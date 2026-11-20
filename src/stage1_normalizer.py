"""
Stage 1: Deterministic Unicode Canonical Normalizer & Financial Number Guard
Module for high-speed, rule-based Thai OCR pre-processing (< 0.2 ms / line).
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


# Thai Unicode Ranges
# Base Consonants: 0E01 - 0E2E
# Vowels Above: 0E31 (Mai Han-Akat), 0E34 (Sara I) - 0E37 (Sara Uee)
# Vowels Below: 0E38 (Sara U), 0E39 (Sara Oo), 0E3A (Phinthu)
# Tone Marks: 0E48 (Mai Ek) - 0E4B (Mai Chattawa)
# Diacritics Above: 0E4C (Thanthakhat / Ga-ran), 0E4D (Nikhahit), 0E47 (Maitaikhu)
# Vowels Following: 0E30 (Sara A), 0E32 (Sara Aa), 0E33 (Sara Am), 0E45 (Lakkhangyao)

RE_DOUBLE_SARA_E = re.compile(r"\u0E40\u0E40")  # เ + เ -> แ
RE_SARA_AM_SPLIT = re.compile(r"\u0E4D\u0E32")  # ํ + า -> ำ
RE_SARA_AM_SWAPPED = re.compile(r"\u0E32\u0E4D")  # า + ํ -> ำ

# Ghost Spacing Fixer: Removes accidental OCR spaces between base/vowels and floating diacritics
# e.g. "ท ี่" -> "ที่", "ที ่" -> "ที่", "ส ำนักงาน" -> "สำนักงาน"
RE_GHOST_SPACING = re.compile(r"(?<=[\u0E01-\u0E2E\u0E31\u0E34-\u0E3A\u0E47-\u0E4E])\s+(?=[\u0E31\u0E33\u0E34-\u0E3A\u0E47-\u0E4E])")

# Reordering: Consonant + Tone + (Above/Below Vowel) -> Consonant + Vowel + Tone
RE_TONE_BEFORE_ABOVE_VOWEL = re.compile(r"([\u0E01-\u0E2E])([\u0E48-\u0E4B])([\u0E31\u0E34-\u0E37\u0E47])")
RE_TONE_BEFORE_BELOW_VOWEL = re.compile(r"([\u0E01-\u0E2E])([\u0E48-\u0E4B])([\u0E38\u0E39\u0E3A])")

# Financial & Numeric patterns: e.g. "1,000.00", "500", "5,000.-", "1,200/-", "1234567890123"
# Using lookaround (?<![\d]) and (?![\d]) instead of \b so it matches unspaced Thai words (e.g. "ยอดเงิน1,000.00บาท")
# Extended with optional currency punctuation (?:\.-|/-)? to protect Thai currency formats
RE_NUMERIC_TOKEN = re.compile(r"(?<![\d])(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:\.-|/-)?(?![\d])")

# Alphanumeric confusions inside numeric sequences (e.g. 1,O00 -> 1,000, 5O0 -> 500)
RE_NUMERIC_CONFUSION = re.compile(r"(?<=\d)[Ooถ](?=\d)|(?<=[,\.])([Ooถ])(?=\d)|(?<=\d)([Ooถ])(?=[,\.])")


@dataclass
class Stage1Result:
    original_text: str
    normalized_text: str
    masked_text: str
    number_mapping: Dict[str, str] = field(default_factory=dict)
    changes_count: int = 0


class Stage1Normalizer:
    """
    Deterministic rule-based normalizer designed to fix Unicode anomalies and
    safeguard numeric values with Hard Regex Guard.
    """

    def __init__(self, enable_number_guard: bool = True):
        self.enable_number_guard = enable_number_guard

    def normalize_unicode(self, text: str) -> str:
        """
        Normalize Thai Unicode character sequences:
        - Merges double Sara E (\u0E40\u0E40) into Sara Ae (\u0E41).
        - Merges decomposed Sara Am (\u0E4D\u0E32 or \u0E32\u0E4D) into Sara Am (\u0E33).
        - Reorders misplaced tone marks to standard canonical order (Base -> Vowel -> Tone).
        """
        if not text:
            return ""

        # 1. Merge double Sara E
        text = RE_DOUBLE_SARA_E.sub("\u0E41", text)

        # 2. Merge decomposed Sara Am
        text = RE_SARA_AM_SPLIT.sub("\u0E33", text)
        text = RE_SARA_AM_SWAPPED.sub("\u0E33", text)

        # 3. Canonical reordering of Tone marks and Vowels
        # Tone + Above Vowel -> Above Vowel + Tone
        text = RE_TONE_BEFORE_ABOVE_VOWEL.sub(r"\1\3\2", text)
        # Tone + Below Vowel -> Below Vowel + Tone
        text = RE_TONE_BEFORE_BELOW_VOWEL.sub(r"\1\3\2", text)

        # 4. Ghost Spacing Defragmentation: Remove OCR space gaps before diacritics
        text = RE_GHOST_SPACING.sub("", text)

        # 4.1 Normalize broken prefix 'อา เพอ' -> 'อำเภอ' while strictly preserving original input spacing
        text = re.sub(r"(^|[\s\(\[])อา\s+เพอ(?=\s+|$)", r"\g<1>อำเภอ", text)
        text = re.sub(r"[ ]{2,}", " ", text)

        # 4.2 Strip Phinthu (0E3A) OCR noise: Phinthu is non-standard in modern official Thai documents
        text = re.sub(r"\s*\u0E3A\s*", " ", text)
        text = re.sub(r"\u0E3A", "", text)
        text = re.sub(r"[ ]{2,}", " ", text)

        # 5. Pre-masking Alphanumeric & Decimal Normalization:
        # Convert o/O/d/D to 0 around decimal points (e.g. o.10, o.o5, d.o1 -> 0.10, 0.05, 0.01)
        text = re.sub(r"(^|[\s\(\[<])[oOdD](?=\.[0-9oOdD])", r"\g<1>0", text)
        text = re.sub(r"(?<=\.)[oOdD](?=[0-9oOdD]|\b|$)", "0", text)
        for _ in range(2):
            text = re.sub(r"(?<=\d)[OoถdD](?=\d)|(?<=[,\.])[OoถdD](?=\d)|(?<=\d)([OoถdD])(?=[,\.]\d)", "0", text)

        return text

    def mask_numbers(self, text: str) -> Tuple[str, Dict[str, str]]:
        """
        Detect and replace numeric/financial figures with immutable token anchors
        e.g. '<NUM_0>', '<NUM_1>' to prevent model hallucination during generative restoration.
        """
        number_mapping: Dict[str, str] = {}
        counter = 0

        def replace_num(match: re.Match) -> str:
            nonlocal counter
            token = f"<NUM_{counter}>"
            number_mapping[token] = match.group(0)
            counter += 1
            return token

        masked_text = RE_NUMERIC_TOKEN.sub(replace_num, text)
        return masked_text, number_mapping

    @staticmethod
    def unmask_numbers(text: str, number_mapping: Dict[str, str]) -> str:
        """
        Restore original numeric/financial tokens from mapping.
        """
        if not number_mapping:
            return text
        unmasked_text = text
        for token, original_val in number_mapping.items():
            unmasked_text = unmasked_text.replace(token, original_val)
        return unmasked_text

    def process(self, text: str) -> Stage1Result:
        """
        Execute full Stage 1 pipeline:
        1. Normalize Unicode
        2. Apply Hard Regex Guard (if enabled)
        """
        normalized = self.normalize_unicode(text)
        if self.enable_number_guard:
            masked, mapping = self.mask_numbers(normalized)
        else:
            masked, mapping = normalized, {}

        changes_count = 0
        if normalized != text:
            changes_count += 1

        return Stage1Result(
            original_text=text,
            normalized_text=normalized,
            masked_text=masked,
            number_mapping=mapping,
            changes_count=changes_count,
        )
