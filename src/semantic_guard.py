"""
Semantic Guard & Edit Radius Restriction:
Enforces strict minimal edit boundaries to prevent paraphrasing, hallucination,
and polarity inversion (e.g. 'ชำระแล้ว' <-> 'ยังไม่ชำระ').
"""

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import List, Tuple

from eval_metrics import levenshtein_distance


NEGATION_KEYWORDS = {
    "ไม่", "ยังไม่", "มิ", "ยกเลิก", "ค้าง", "ค้างชำระ", "ขาด", "ห้าม", "ชำระแล้ว"
}

RE_NUMERIC_TOKENS = re.compile(r"<NUM_\d+>")
# Raw financial numbers & quantities (e.g. "1,000.00", "500", "12345")
RE_RAW_DIGITS = re.compile(r"(?<![\d])(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d])")


@dataclass
class GuardResult:
    original_text: str
    proposed_text: str
    final_text: str
    passed: bool
    action: str  # "ACCEPT", "REVERT_STAGE1", "FLAG_SEMANTIC_RISK"
    violations: List[str] = field(default_factory=list)
    sentence_edit_distance: int = 0
    edit_ratio: float = 0.0


class SemanticGuard:
    """
    Guards text integrity against excessive modifications or polarity inversions.
    """

    def __init__(
        self,
        max_sentence_edit_ratio: float = 0.20,
        enable_polarity_guard: bool = True,
        mode: str = "conservative",
    ):
        self.mode = mode.lower()
        if self.mode == "balanced":
            self.max_sentence_edit_ratio = max(max_sentence_edit_ratio, 0.40)
        else:
            self.max_sentence_edit_ratio = max_sentence_edit_ratio
        self.enable_polarity_guard = enable_polarity_guard

    @staticmethod
    def recover_trailing_truncation(original: str, proposed: str) -> str:
        """
        Detects and recovers from off-by-one byte/character truncation at the end of the string.
        e.g. original ends with 'บาท', proposed ends with 'บา' -> restore 'บาท'.
        Works for both space-delimited tokens and unspaced Thai strings.
        """
        if not proposed or not original:
            return proposed

        orig_stripped = original.rstrip()
        prop_stripped = proposed.rstrip()

        trailing_spaces = proposed[len(prop_stripped):]

        # Case 1: Token-based check
        orig_tokens = orig_stripped.split()
        prop_tokens = prop_stripped.split()

        if orig_tokens and prop_tokens:
            last_orig = orig_tokens[-1]
            last_prop = prop_tokens[-1]

            if len(last_orig) > len(last_prop) and last_orig.startswith(last_prop):
                diff = last_orig[len(last_prop):]
                if len(diff) <= 3:
                    return prop_stripped + diff + trailing_spaces

        # Case 2: Unspaced full string prefix check
        if len(orig_stripped) > len(prop_stripped) and orig_stripped.startswith(prop_stripped):
            diff = orig_stripped[len(prop_stripped):]
            if len(diff) <= 3:
                return prop_stripped + diff + trailing_spaces

        return proposed

    @staticmethod
    def max_allowed_word_edits(word_len: int) -> int:
        """
        Adaptive word edit threshold:
        max(2, min(4, ceil(0.35 * len(word))))
        Allows 2 edits for short 2-3 char words (e.g. broken vowels 'ก+ํ+า')
        and expands up to 4 edits for longer Thai words (e.g. >= 9 chars).
        """
        if word_len <= 0:
            return 0
        return max(2, min(4, math.ceil(0.35 * word_len)))

    def check_number_token_preservation(self, original: str, proposed: str) -> bool:
        """
        Ensures all Stage 1 numeric tokens e.g. <NUM_0>, <NUM_1> are preserved
        with exact identical frequencies. Returns True if intact.
        """
        orig_tokens = RE_NUMERIC_TOKENS.findall(original)
        prop_tokens = RE_NUMERIC_TOKENS.findall(proposed)
        return Counter(orig_tokens) == Counter(prop_tokens)

    def check_raw_number_preservation(self, original: str, proposed: str) -> bool:
        """
        Ensures all raw financial figures and quantities (e.g. '1,500.00', '250')
        are preserved with exact identical values and frequencies.
        Guards against digit mutation and hallucination even when masking is disabled.
        """
        orig_nums = RE_RAW_DIGITS.findall(original)
        prop_nums = RE_RAW_DIGITS.findall(proposed)
        return Counter(orig_nums) == Counter(prop_nums)

    @staticmethod
    def check_markdown_pipe_preservation(original: str, proposed: str) -> bool:
        """
        Ensures Markdown table column separators ('|') are not deleted, merged,
        or added, safeguarding document parsing and table layouts.
        """
        return original.count("|") == proposed.count("|")

    def check_polarity_shift(self, original: str, proposed: str) -> bool:
        """
        Detects if critical negation or payment status keywords were flipped.
        Returns True if a polarity shift is detected (Violation).
        """
        for kw in NEGATION_KEYWORDS:
            in_orig = kw in original
            in_prop = kw in proposed
            if in_orig != in_prop:
                return True
        return False

    def validate(self, original: str, proposed: str) -> GuardResult:
        # Step 0: Trailing truncation recovery
        proposed = self.recover_trailing_truncation(original, proposed)

        # Step 0.1: Whitespace syntax symmetry for '%'
        if " %" in original and "%" in proposed and " %" not in proposed:
            proposed = re.sub(r"(?<=\S)\%", " %", proposed)

        if original == proposed:
            return GuardResult(
                original_text=original,
                proposed_text=proposed,
                final_text=proposed,
                passed=True,
                action="ACCEPT",
                violations=[],
                sentence_edit_distance=0,
                edit_ratio=0.0,
            )

        violations = []
        n_orig = max(1, len(original))
        sentence_edits = levenshtein_distance(original, proposed)
        edit_ratio = round(sentence_edits / n_orig, 4)

        # 0. Check numeric token preservation (<NUM_0>, <NUM_1>) and raw numbers
        if not self.check_number_token_preservation(original, proposed):
            violations.append("NUMERIC_TOKEN_CORRUPTED_OR_LOST")

        if not self.check_raw_number_preservation(original, proposed):
            violations.append("RAW_NUMERIC_TOKEN_MUTATION_DETECTED")

        # 0.05 Check for content truncation (dropping >= 3 non-punctuation characters)
        orig_clean = re.sub(r"[\s\.\-\,/:;\"\'\(\)\[\]{}|]+", "", original)
        prop_clean = re.sub(r"[\s\.\-\,/:;\"\'\(\)\[\]{}|]+", "", proposed)
        if len(orig_clean) - len(prop_clean) >= 3:
            violations.append(f"SENTENCE_TRUNCATION_DETECTED (char_drop={len(orig_clean) - len(prop_clean)})")

        # 0.06 Check English/Latin word preservation (prevent dropping genuine English words >= 2 chars)
        orig_en = set(w.lower() for w in re.findall(r"[A-Za-z]{2,}", original))
        prop_en = set(w.lower() for w in re.findall(r"[A-Za-z]{2,}", proposed))
        if orig_en - prop_en:
            violations.append(f"ALPHABETIC_TOKEN_DROPPED ({orig_en - prop_en})")

        # 0.1 Check Markdown table syntax integrity
        if not self.check_markdown_pipe_preservation(original, proposed):
            violations.append("MARKDOWN_TABLE_PIPE_COUNT_MISMATCH")

        # 1. Check sentence edit bounds (adaptive for short sentences: max(3 in balanced mode, ceil(ratio * n_orig)))
        min_allowed = 3 if self.mode == "balanced" else 2
        max_allowed_sentence_edits = max(min_allowed, math.ceil(self.max_sentence_edit_ratio * n_orig))
        if sentence_edits > max_allowed_sentence_edits:
            violations.append(f"SENTENCE_EDIT_RATIO_EXCEEDED (edits={sentence_edits} > allowed={max_allowed_sentence_edits}, ratio={edit_ratio})")

        # 2. Check word edit distance for whitespace-delimited tokens
        orig_words = original.split()
        prop_words = proposed.split()
        if len(orig_words) == len(prop_words):
            for w_orig, w_prop in zip(orig_words, prop_words):
                if w_orig != w_prop:
                    w_edits = levenshtein_distance(w_orig, w_prop)
                    allowed = self.max_allowed_word_edits(len(w_orig))
                    if w_edits > allowed:
                        violations.append(f"WORD_EDIT_EXCEEDED ('{w_orig}' -> '{w_prop}': edits={w_edits} > {allowed})")

        # 3. Check Polarity / Antonym Inversion
        if self.enable_polarity_guard and self.check_polarity_shift(original, proposed):
            violations.append("POLARITY_KEYWORD_SHIFT_DETECTED")

        # 4. Dictionary Degradation Guard (Prevents corrupting valid Thai words into non-words)
        try:
            from risk_router import _get_thai_words
            tw = _get_thai_words()
            if tw:
                from pythainlp.tokenize import word_tokenize
                toks_orig = [t for t in word_tokenize(original, engine="newmm") if len(t) >= 2]
                toks_prop = [t for t in word_tokenize(proposed, engine="newmm") if len(t) >= 2]
                for wo in toks_orig:
                    if wo in tw:
                        for wp in toks_prop:
                            if wp not in toks_orig and wp not in tw and levenshtein_distance(wo, wp) == 1:
                                violations.append(f"DICTIONARY_DEGRADATION_DETECTED ('{wo}' -> '{wp}')")
                                break
        except Exception:
            pass

        # Action Policy
        if violations:
            return GuardResult(
                original_text=original,
                proposed_text=proposed,
                final_text=original,  # Revert to original
                passed=False,
                action="REVERT_STAGE1",
                violations=violations,
                sentence_edit_distance=sentence_edits,
                edit_ratio=edit_ratio,
            )

        return GuardResult(
            original_text=original,
            proposed_text=proposed,
            final_text=proposed,
            passed=True,
            action="ACCEPT",
            violations=[],
            sentence_edit_distance=sentence_edits,
            edit_ratio=edit_ratio,
        )
