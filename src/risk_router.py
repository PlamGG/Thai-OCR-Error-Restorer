"""
Risk Proxy Router:
Calculates a physical Risk Score (R in [0, 1]) from surface features of raw OCR text
without requiring ground truth, and routes into Zone 1 (Clean), Zone 2 (Safe),
Zone 3 (Guarded), or Zone 4 (Dead).
"""

import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional


# Pattern definitions
RE_INVALID_UNICODE = re.compile(
    r"\u0E40\u0E40|"  # เ + เ
    r"\u0E4D\u0E32|\u0E32\u0E4D|"  # ํ + า or า + ํ
    r"[\u0E01-\u0E2E][\u0E48-\u0E4B][\u0E31\u0E34-\u0E37\u0E38\u0E39\u0E3A\u0E47]"  # Tone before Vowel
)
# Visual confusion: Latin chars or solitary digits confusing with Thai
RE_CONFUSION_CHARS = re.compile(r"[uwslISOo015]")
RE_ARTIFACTS = re.compile(r"[\.\-\',_~`\|\^/]")
# Intra-word space fragmentation from OCR errors (not normal clause spacing)
RE_OCR_SPACE_FRAGMENTATION = re.compile(
    r"\s+[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E]|"  # Space before floating vowel/tone
    r"[\u0E40-\u0E44]\s+[\u0E01-\u0E2E]|"      # Space after leading vowel
    r"(?:^|\s)[\u0E01-\u0E2E]\s+[\u0E01-\u0E2E](?:\s|$)" # Isolated single Thai consonants
)

# Common Thai OCR Phonetic / Glyph Confusion Patterns (Valid Unicode but corrupted semantics)
RE_PHONETIC_TYPOS = re.compile(
    r"(ไน|ไช้|ไคร|ไต้|ไฮ้|เขด|วัดถุ|อันดราย|หรีอ|ดวาม|ดาม|แด่|รัย|โทย|ฝ่าฝิน|ฉะต้อง|ก้าหนด|ทีมี|มืความผิด|"
    r"สนทรัพย์|หมุนเวยน|จานวนเงน|ลานบาท|เทยบเทา|สทธ|สินเชือ|เช่าชือ|ผู้ไ้|ชือสินค้า|เชั่วโมง|ฬ้าผ่า|"
    r"ฉะลดลง|เกิดขื้น|สิ่งปลูกูสร้าง|ความแเข็งแรง|ฝุนละออง|โดยทัวไป|พายฝน|พื้นที|เนืองจาก)"
)

# Intra-word dot corruption (e.g. 'กราร.าากลา') which is dead-zone OCR noise, not standard abbreviation
RE_DEADZONE_INTRAWORD_DOT = re.compile(r"[\u0E01-\u0E2E][\u0E00-\u0E7F]+\.[\u0E00-\u0E7F]+[\u0E01-\u0E2E]")

_THAI_WORDS_SET = None

def _get_thai_words():
    global _THAI_WORDS_SET
    if _THAI_WORDS_SET is None:
        try:
            import os
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            p_dir = os.path.join(base_dir, "models", "pythainlp_data")
            os.environ.setdefault("PYTHAINLP_DATA_DIR", p_dir)
            from pythainlp.corpus import thai_words
            _THAI_WORDS_SET = set(thai_words())
        except Exception:
            _THAI_WORDS_SET = set()
    return _THAI_WORDS_SET


@dataclass
class RiskAssessment:
    text: str
    risk_score: float
    zone: str
    action: str
    breakdown: Dict[str, float]


class RiskProxyRouter:
    """
    Evaluates runtime OCR text risk and partitions execution into 4 zones.
    Default weights and thresholds based on Production-First Specification.
    """

    def __init__(
        self,
        w_unicode: float = 0.25,
        w_confusion: float = 0.20,
        w_artifact: float = 0.20,
        w_space: float = 0.15,
        w_oov: float = 0.20,
        w_conf_penalty: float = 0.10,
        th_zone1: float = 0.15,
        th_zone2: float = 0.35,
        th_zone4: float = 0.45,
    ):
        self.w_unicode = w_unicode
        self.w_confusion = w_confusion
        self.w_artifact = w_artifact
        self.w_space = w_space
        self.w_oov = w_oov
        self.w_conf_penalty = w_conf_penalty

        self.th_zone1 = th_zone1
        self.th_zone2 = th_zone2
        self.th_zone4 = th_zone4

    def compute_risk_score(self, text: str, ocr_confidence: Optional[float] = None) -> RiskAssessment:
        if not text:
            return RiskAssessment(
                text="",
                risk_score=0.0,
                zone="ZONE_1",
                action="BYPASS_CLEAN",
                breakdown={"u_density": 0.0, "c_density": 0.0, "a_density": 0.0, "w_density": 0.0, "d_density": 0.0, "conf_penalty": 0.0},
            )

        n_chars = max(1, len(text))

        # Latin / Equation Guard: if proportion of English letters or math/equation symbols > 20%, bypass Zone 1
        latin_eq_matches = len(re.findall(r"[A-Za-z=+\-*/<>^~√±≤≥≠≈∞∑∫∂%_|\\]", text))
        if (latin_eq_matches / n_chars) > 0.20:
            return RiskAssessment(
                text=text,
                risk_score=0.0,
                zone="ZONE_1",
                action="BYPASS_CLEAN",
                breakdown={
                    "u_density": 0.0,
                    "c_density": 0.0,
                    "a_density": 0.0,
                    "w_density": 0.0,
                    "d_density": 0.0,
                    "conf_penalty": 0.0,
                },
            )

        # 1. Invalid Unicode density
        u_matches = len(RE_INVALID_UNICODE.findall(text))
        u_density = min(1.0, (u_matches * 2) / n_chars)

        # 2. Visual Confusion density
        c_matches = len(RE_CONFUSION_CHARS.findall(text))
        c_density = min(1.0, (c_matches * 2) / n_chars)

        # 3. Artifact density
        a_matches = len(RE_ARTIFACTS.findall(text))
        a_density = min(1.0, a_matches / n_chars)

        # 4. Whitespace Fragmentation density
        w_matches = len(RE_OCR_SPACE_FRAGMENTATION.findall(text))
        w_density = min(1.0, (w_matches * 2) / n_chars)

        # 5. Typo & OOV Dictionary density
        d_matches = len(RE_PHONETIC_TYPOS.findall(text))
        if d_matches == 0 and len(text) > 3:
            try:
                from pythainlp.tokenize import word_tokenize
                tw = _get_thai_words()
                if tw:
                    toks = word_tokenize(text, engine="newmm")
                    single_thai = [t for t in toks if len(t) == 1 and "\u0E01" <= t <= "\u0E2E"]
                    d_matches += len(single_thai)
            except Exception:
                pass
        d_density = min(1.0, (d_matches * 2) / n_chars)

        # 6. OCR Confidence Penalty
        if ocr_confidence is not None:
            conf_penalty = max(0.0, min(1.0, 1.0 - ocr_confidence))
        else:
            conf_penalty = 0.0

        # Calibrated Multi-signal Formulation:
        raw_weighted_density = (
            self.w_unicode * u_density
            + self.w_confusion * c_density
            + self.w_artifact * a_density
            + self.w_space * w_density
            + self.w_oov * d_density
            + self.w_conf_penalty * conf_penalty
        )

        if raw_weighted_density == 0.0:
            risk_score = 0.0
        else:
            # Calibrated scaling maps realistic OCR noise (3-15% CER) into Zone 2/3 (0.15-0.45)
            # and catastrophic noise (artifacts > 0.35) directly into Zone 4 (>= 0.45).
            risk_score = min(
                1.0,
                0.12 + 2.5 * raw_weighted_density + (0.20 if a_density >= 0.35 else 0.0)
            )

        risk_score = round(min(1.0, max(0.0, risk_score)), 4)

        # Routing Policy
        if RE_DEADZONE_INTRAWORD_DOT.search(text):
            zone = "ZONE_4"
            action = "BYPASS_DEAD"
            risk_score = 0.95
        elif risk_score < self.th_zone1:
            zone = "ZONE_1"
            action = "BYPASS_CLEAN"
        elif risk_score <= self.th_zone2:
            zone = "ZONE_2"
            action = "PROCESS_MODEL"
        elif risk_score < self.th_zone4:
            zone = "ZONE_3"
            action = "PROCESS_GUARDED"
        else:
            zone = "ZONE_4"
            action = "BYPASS_DEAD"

        return RiskAssessment(
            text=text,
            risk_score=risk_score,
            zone=zone,
            action=action,
            breakdown={
                "u_density": round(u_density, 4),
                "c_density": round(c_density, 4),
                "a_density": round(a_density, 4),
                "w_density": round(w_density, 4),
                "d_density": round(d_density, 4),
                "conf_penalty": round(conf_penalty, 4),
            },
        )
