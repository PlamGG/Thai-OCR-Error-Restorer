"""
Synthetic OCR Noise Generator for Thai Text.
Simulates 5 realistic OCR failure categories + Loopless fonts + Identity Mapping.
Based on ACL 2024 Findings and Swedish ByT5 research.
"""

import random
from typing import Dict, List, Tuple


# Visual Confusion Pairs (Looped fonts + Loopless fonts + Alphanumeric)
CONFUSION_PAIRS: Dict[str, List[str]] = {
    # Looped Consonants
    "ข": ["ช", "ซ"],
    "ช": ["ข", "ซ"],
    "ซ": ["ข", "ช"],
    "บ": ["ป", "ย"],
    "ป": ["บ"],
    "ด": ["ต", "ค"],
    "ต": ["ด", "ค"],
    "ค": ["ด", "ต"],
    "ถ": ["ภ", "0"],
    "ภ": ["ถ", "ก"],
    "ญ": ["ณ"],
    "ณ": ["ญ"],
    "ผ": ["ฝ", "ย"],
    "ฝ": ["ผ"],
    # Loopless Fonts (Modern corporate fonts: Sukhumvit, Kanit)
    "น": ["u", "บ"],
    "ม": ["w"],
    "ร": ["s", "5"],
    "ก": ["ภ"],
    # Alphanumeric Confusions
    "0": ["O", "ถ", "D"],
    "O": ["0", "D"],
    "1": ["l", "I", "เ"],
    "l": ["1", "I", "เ"],
    "I": ["1", "l"],
    "5": ["S", "ร"],
    "8": ["B"],
}

# Diacritics subject to dropping or detachment
TONE_MARKS = ["\u0E48", "\u0E49", "\u0E4A", "\u0E4B"]  # ่ ้ ๊ ๋
UPPER_VOWELS = ["\u0E31", "\u0E34", "\u0E35", "\u0E36", "\u0E37"]  # ั ิ ี ึ ื
LOWER_VOWELS = ["\u0E38", "\u0E39"]  # ุ ู


class ThaiOCRNoiseGenerator:
    """
    Simulates realistic OCR degradation on clean Thai text strings.
    """

    def __init__(self, seed: int = 42):
        self.rng = random.Random(seed)

    def inject_noise(self, text: str, cer_target: float = 0.15) -> str:
        """
        Inject synthetic OCR errors targeted at approximately `cer_target` error rate.
        Error categories:
        1. Glyph Splitting / Merging (เ+เ <-> แ, ํ+า <-> ำ)
        2. Diacritic Dropping (สระลอย / วรรณยุกต์หลุด)
        3. Visual Confusion Substitution (Looped & Loopless)
        4. Smudge / Scan Artifacts (แทรกจุดหรือขีดลอย)
        5. Whitespace Anomaly (ช่องว่างตัดคำแตก)
        """
        if not text or cer_target <= 0.0:
            return text

        chars = list(text)
        n_chars = len(chars)
        # Determine number of operations based on target CER
        num_errors = max(1, int(n_chars * cer_target))

        for _ in range(num_errors):
            error_type = self.rng.choices(
                ["substitute", "drop_diacritic", "split_glyph", "artifact", "space"],
                weights=[0.40, 0.25, 0.15, 0.10, 0.10],
                k=1,
            )[0]

            idx = self.rng.randint(0, len(chars) - 1)
            char = chars[idx]

            if error_type == "substitute":
                if char in CONFUSION_PAIRS:
                    chars[idx] = self.rng.choice(CONFUSION_PAIRS[char])

            elif error_type == "drop_diacritic":
                # Find diacritics to drop
                diacritic_indices = [
                    i for i, c in enumerate(chars) if c in TONE_MARKS or c in UPPER_VOWELS or c in LOWER_VOWELS
                ]
                if diacritic_indices:
                    drop_idx = self.rng.choice(diacritic_indices)
                    chars.pop(drop_idx)

            elif error_type == "split_glyph":
                # แ -> เเ, ำ -> ํ า, า -> ๅ
                if char == "แ":
                    chars[idx] = "เเ"
                elif char == "ำ":
                    chars[idx] = "\u0E4D\u0E32"
                elif char == "า":
                    chars[idx] = "\u0E45"  # ลากข้างยาว

            elif error_type == "artifact":
                # Insert scan smudges e.g. stray dots or dashes
                smudge = self.rng.choice([".", "-", "'", ","])
                chars.insert(idx, smudge)

            elif error_type == "space":
                # OCR broken spacing inside Thai words
                chars.insert(idx, " ")

        return "".join(chars)

    def generate_pair(self, clean_text: str, is_identity: bool = False, noise_bin: float = 0.15) -> Tuple[str, str]:
        """
        Generate a single (corrupted, clean) training pair.
        If is_identity is True (25% Swedish ByT5 rule), returns clean_text without noise.
        """
        if is_identity:
            return clean_text, clean_text
        corrupted = self.inject_noise(clean_text, cer_target=noise_bin)
        return corrupted, clean_text

    def create_batch(
        self, clean_texts: List[str], identity_ratio: float = 0.25
    ) -> List[Dict[str, str]]:
        """
        Produce a list of training examples with exact 25% identity pairs
        and multi-noise level distribution (5%, 15%, 25% CER).
        """
        results: List[Dict[str, str]] = []
        noise_bins = [0.05, 0.15, 0.25]
        noise_weights = [0.30, 0.35, 0.35]

        for text in clean_texts:
            is_id = self.rng.random() < identity_ratio
            if is_id:
                corrupted, clean = self.generate_pair(text, is_identity=True)
                noise_lvl = 0.0
            else:
                bin_choice = self.rng.choices(noise_bins, weights=noise_weights, k=1)[0]
                corrupted, clean = self.generate_pair(text, is_identity=False, noise_bin=bin_choice)
                noise_lvl = bin_choice

            results.append({
                "corrupted": corrupted,
                "clean": clean,
                "is_identity": is_id,
                "noise_target": noise_lvl,
            })

        return results
