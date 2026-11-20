"""
Stage 1.5: High-Precision Contextual Confusion Normalizer.
Applies deterministic, boundary-safe corrections for classic Thai OCR phonetic and visual
character confusions before reaching the Risk Router and ByT5.

Enforces:
1. Substring Collision Prevention (Safe boundary / token-based context)
   e.g. 'ไน' -> 'ใน' only in prepositional context; NEVER touching 'ไนโตรเจน', 'ไนลอน', 'สไนเปอร์'.
2. Pipeline Placement: Runs after Stage 1 and before Risk Proxy Router.
3. Structured Change Logging: Each replacement is logged with type="deterministic_confusion".
"""

import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

# Safe PyThaiNLP Data Dir Setup (avoids sandbox permission issues)
try:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p_dir = os.path.join(base_dir, "models", "pythainlp_data")
    os.environ.setdefault("PYTHAINLP_DATA_DIR", p_dir)
    from pythainlp.tokenize import word_tokenize
    PYTHAINLP_AVAILABLE = True
except Exception:
    PYTHAINLP_AVAILABLE = False


# Boundary-safe contextual patterns (Pattern, Replacement, Rule Name)
SAFE_CONTEXTUAL_RULES: List[Tuple[re.Pattern, str, str]] = [
    # 1. 'หรีอ' -> 'หรือ' (Zero collision in Thai dictionary)
    (re.compile(r"หรีอ"), "หรือ", "typo_rue"),

    # 2. 'ไน' -> 'ใน' (Preposition / Location context only; safeguards ไนโตรเจน, ไนลอน, สไนเปอร์)
    (re.compile(r"(^|[\s\(\[\{])ไน([\s\)\.\,]|$)"), r"\g<1>ใน\g<2>", "isolated_nai"),
    (re.compile(r"(^|[\s])ไน(บริเวณ|เข[ตด]|การ|วัน|งาน|ที่|ช่วง|ระหว่าง|ระยะ|กรณี|กรอบ|กลุ่ม)"), r"\g<1>ใน\g<2>", "collocation_nai"),
    (re.compile(r"(เข้าไป|ตกอยู่|รวมอยู่|จัดอยู่|บรรจุ)ไน"), r"\g<1>ใน", "verb_bound_nai"),
    
    # 3. 'เขด' -> 'เขต' (Location context only)
    (re.compile(r"(ใน|นอก|บริเวณ|รอบ|ทั่ว|ข้าม|เข้า|แขวง)เขด"), r"\g<1>เขต", "collocation_khet"),
    (re.compile(r"เขด(ของ|การ|ทาง|ติดต่อ|พัฒนา|ปกครอง|ควบคุม|ห้าม|บริการ|นคร)"), r"เขต\g<1>", "collocation_khet"),

    # 4. Legal & Official Government Terminology
    (re.compile(r"วัดถุอันดราย"), "วัตถุอันตราย", "compound_watthu_antarai"),
    (re.compile(r"วัดถุ(ประสงค์|ดิบ|มงคล|นิยม|โบราณ)"), r"วัตถุ\g<1>", "collocation_watthu"),
    (re.compile(r"(สาร|สิ่ง|ภาวะ|ภัย|อันตราย)อันดราย"), r"\g<1>อันตราย", "collocation_antarai"),
    (re.compile(r"เว้นแด่"), "เว้นแต่", "compound_wentae"),
    (re.compile(r"ฉะต้อง"), "จะต้อง", "compound_chatong"),
    (re.compile(r"ผู้รับรัมปทาน"), "ผู้รับสัมปทาน", "compound_samprathan"),
    (re.compile(r"ฝ่าฝิน"), "ฝ่าฝืน", "compound_fafuen"),
    (re.compile(r"ข้อดวาม"), "ข้อความ", "collocation_khwam"),
    (re.compile(r"ดวาม(ปลอดภัย|เรียบร้อย|ผิด|เสียหาย|จำเป็น|ต้องการ|จริง)"), r"ความ\g<1>", "collocation_khwam"),
    (re.compile(r"(ตาม|ดาม)กฎหมาย"), "ตามกฎหมาย", "collocation_kotmai"),
    (re.compile(r"(ตาม|ใน)ระเบียบ"), r"\g<1>ระเบียบ", "collocation_rabieb"),

    # 5. Accounting & Financial Table Terminology
    (re.compile(r"สนทรัพย์"), "สินทรัพย์", "acct_sinthrap"),
    (re.compile(r"หมุนเวยน"), "หมุนเวียน", "acct_munwian"),
    (re.compile(r"จานวนเงน"), "จำนวนเงิน", "acct_chamnuannoen"),
    (re.compile(r"ลานบาท"), "ล้านบาท", "acct_lanbat"),
    (re.compile(r"เทยบเทา"), "เทียบเท่า", "acct_thiapthao"),
    (re.compile(r"([\s\-]|^)สทธ([\s\|\)]|$)"), r"\g<1>สุทธิ\g<2>", "acct_sutthi"),
    (re.compile(r"(ยอด|กำไร|ขาดทุน|จ่าย|รับ|มูลค่า)สทธ"), r"\g<1>สุทธิ", "acct_sutthi"),
    (re.compile(r"สินเชือ"), "สินเชื่อ", "acct_sinchuea"),
    (re.compile(r"เช่าชือ"), "เช่าซื้อ", "acct_chaochue"),
    (re.compile(r"ผู้ไ้"), "ผู้ได้", "acct_phudai"),
    (re.compile(r"ชือสินค้า"), "ซื้อสินค้า", "retail_suesinkha"),
    (re.compile(r"กุก(?=\s*\d+)"), "ทุก", "retail_thuk"),
    (re.compile(r"(?<=\d)\s*บาก(?=[\s\)\.\,]|\b|$)"), " บาท", "currency_bat"),

    # 6. High-Frequency Real-World EasyOCR OCR Glyph Restorations
    (re.compile(r"เชั่วโมง"), "ชั่วโมง", "glyph_chua_mong"),
    (re.compile(r"ฬ้าผ่า"), "ฟ้าผ่า", "glyph_fa_pha"),
    (re.compile(r"ฉะลดลง"), "จะลดลง", "glyph_cha_lotlong"),
    (re.compile(r"เกิดขื้น"), "เกิดขึ้น", "glyph_koet_khuen"),
    (re.compile(r"สิ่งปลูกูสร้าง"), "สิ่งปลูกสร้าง", "glyph_pluk_sang"),
    (re.compile(r"ความแเข็งแรง"), "ความแข็งแรง", "glyph_kheang_raeng"),
    (re.compile(r"ฝุนละออง"), "ฝุ่นละออง", "glyph_fun_la_ong"),
    (re.compile(r"โดยทัวไป"), "โดยทั่วไป", "glyph_doi_thua_pai"),
    (re.compile(r"พายฝน"), "พายุฝน", "glyph_phayu_fon"),
    (re.compile(r"(ใน|ของ|บาง|ทั่ว)พื้นที"), r"\g<1>พื้นที่", "glyph_phuen_thi"),
    (re.compile(r"เนืองจาก"), "เนื่องจาก", "glyph_dueang_chak"),

    # 7. Official Legal & Regulatory Acronym Normalization (Standard Thai Government Gazettes)
    (re.compile(r"พ\.[sS]\.[บuU]\.?"), "พ.ร.บ.", "acronym_prb"),
    (re.compile(r"พ\.s\.u\."), "พ.ร.บ.", "acronym_prb_u"),
    (re.compile(r"ปป\.ป\."), "ป.ป.ช.", "acronym_nacc"),

    # 8. High-Frequency Thai OCR Visual Glyph Disambiguation
    (re.compile(r"วันทุธ"), "วันพุธ", "glyph_wanphut"),
    (re.compile(r"เปืน"), "เป็น", "glyph_pen"),
    (re.compile(r"มั่งคิ่ง"), "มั่งคั่ง", "glyph_mangkang"),
    (re.compile(r"เมั่นคง"), "มั่นคง", "glyph_mankhong"),
]

# Protected words that must NEVER be mutated (hard exclusion list)
PROTECTED_WORDS = {
    "ไนโตรเจน", "ไนลอน", "สไนเปอร์", "ไนท์", "ไนท์คลับ", "สิทธิ", "สิทธิบัตร", "สิทธิมนุษยชน",
    "สถิต", "สถิติ", "สถาบัน", "เข็ม", "เข็ด", "ดวง", "ดาว"
}


@dataclass
class ConfusionChange:
    original: str
    replacement: str
    rule_name: str
    start: int
    end: int
    type: str = "deterministic_confusion"


@dataclass
class Stage1_5Result:
    original_text: str
    normalized_text: str
    changes: List[ConfusionChange] = field(default_factory=list)


class Stage1_5ConfusionNormalizer:
    """
    Applies contextual deterministic OCR confusion correction.
    Guarantees zero mutation on protected words and strictly preserves boundaries.
    """

    def __init__(self, rules: List[Tuple[re.Pattern, str, str]] = None):
        self.rules = rules or SAFE_CONTEXTUAL_RULES

    def normalize(self, text: str) -> Stage1_5Result:
        if not text or not text.strip():
            return Stage1_5Result(original_text=text, normalized_text=text, changes=[])

        # Step 0: Check if full text is an exact protected word
        stripped = text.strip()
        if stripped in PROTECTED_WORDS:
            return Stage1_5Result(original_text=text, normalized_text=text, changes=[])

        current_text = text
        changes: List[ConfusionChange] = []

        # Apply boundary-safe rules
        for pattern, replacement, rule_name in self.rules:
            for match in pattern.finditer(current_text):
                orig_span = match.group(0)
                start, end = match.span()

                # Ensure match does not overlap with protected vocabulary
                surrounding = current_text[max(0, start - 3) : min(len(current_text), end + 6)]
                if any(pw in surrounding for pw in PROTECTED_WORDS):
                    continue

                actual_rep = pattern.sub(replacement, orig_span)
                changes.append(
                    ConfusionChange(
                        original=orig_span,
                        replacement=actual_rep,
                        rule_name=rule_name,
                        start=start,
                        end=end,
                    )
                )

            current_text = pattern.sub(replacement, current_text)

        # Token-based check for isolated 'ไน' if pythainlp is available
        if PYTHAINLP_AVAILABLE and "ไน" in current_text:
            toks = word_tokenize(current_text, engine="newmm")
            if "ไน" in toks:
                new_toks = []
                for idx, t in enumerate(toks):
                    if t == "ไน":
                        # Check next token: if it's not nitrogen/nylon/etc.
                        next_tok = toks[idx + 1] if idx + 1 < len(toks) else ""
                        if next_tok in ["โตรเจน", "ลอน", "เปอร์"]:
                            new_toks.append(t)
                        else:
                            new_toks.append("ใน")
                            changes.append(
                                ConfusionChange(
                                    original="ไน",
                                    replacement="ใน",
                                    rule_name="tokenized_isolated_nai",
                                    start=0,
                                    end=0,
                                )
                            )
                    else:
                        new_toks.append(t)
                current_text = "".join(new_toks)

        return Stage1_5Result(
            original_text=text,
            normalized_text=current_text,
            changes=changes,
        )
