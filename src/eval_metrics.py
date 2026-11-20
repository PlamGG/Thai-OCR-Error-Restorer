"""
Comprehensive Evaluation Metrics for Thai OCR Error Restoration:
- Character Error Rate (CER) with Whitespace Policies (Preserved / Stripped)
- Relative CER Reduction (%) across Global Edits
- Digit Preservation Rate (DPR)
- Overcorrection Rate (OR)
- Diacritic Restoration Precision / Recall / F1
- Wilson Score Interval for Binomial Proportions (OR / DPR)
- Document-level Cluster Bootstrap & Paired Bootstrap for ByT5 Utility
"""

import math
import re
import unicodedata
from collections import Counter
from typing import Dict, List, Tuple
import numpy as np


# Thai Diacritics
THAI_DIACRITICS = set(
    "\u0E31\u0E34\u0E35\u0E36\u0E37\u0E38\u0E39\u0E3A\u0E47\u0E48\u0E49\u0E4A\u0E4B\u0E4C\u0E4D"
)
# Using lookaround (?<![\d]) and (?![\d]) to support unspaced Thai numeric strings
RE_NUMBERS = re.compile(r"(?<![\d])(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d])")


def levenshtein_distance(s1: str, s2: str) -> int:
    """
    Standard Levenshtein edit distance between two strings.
    """
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)

    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


def compute_cer(
    predictions: List[str],
    references: List[str],
    strip_whitespace: bool = False,
) -> float:
    """
    Calculate Character Error Rate (CER): sum(edits) / sum(len(ref)) after Unicode NFC normalization.
    Optionally strips all whitespace if strip_whitespace=True per R2 Primary vs Supporting Policy.
    """
    total_edits = 0
    total_chars = 0
    for pred, ref in zip(predictions, references):
        p = unicodedata.normalize("NFC", pred)
        r = unicodedata.normalize("NFC", ref)
        if strip_whitespace:
            p = re.sub(r"\s+", "", p)
            r = re.sub(r"\s+", "", r)
        total_edits += levenshtein_distance(p, r)
        total_chars += len(r)

    if total_chars == 0:
        return 0.0
    return total_edits / total_chars


def compute_relative_cer_reduction(
    raw_predictions: List[str],
    restored_predictions: List[str],
    references: List[str],
    strip_whitespace: bool = False,
) -> float:
    """
    Calculate Relative CER Reduction (%):
    ((Raw Edits - Restored Edits) / Raw Edits) * 100
    Evaluated globally across total edits per R2, not by averaging per-line percentages.
    """
    raw_edits = 0
    restored_edits = 0
    for raw, restored, ref in zip(raw_predictions, restored_predictions, references):
        raw_n = unicodedata.normalize("NFC", raw)
        res_n = unicodedata.normalize("NFC", restored)
        ref_n = unicodedata.normalize("NFC", ref)
        if strip_whitespace:
            raw_n = re.sub(r"\s+", "", raw_n)
            res_n = re.sub(r"\s+", "", res_n)
            ref_n = re.sub(r"\s+", "", ref_n)
        raw_edits += levenshtein_distance(raw_n, ref_n)
        restored_edits += levenshtein_distance(res_n, ref_n)

    if raw_edits == 0:
        return 0.0
    return ((raw_edits - restored_edits) / raw_edits) * 100.0


def compute_dpr(predictions: List[str], references: List[str]) -> float:
    """
    Calculate Digit Preservation Rate (DPR):
    Percentage of numeric tokens in the reference that remain intact in the prediction,
    using multiset frequency intersection to strictly track duplicate occurrences.
    Normalizes OCR typos ('o'/'O'/'d'/'D' -> '0') in decimal positions in references
    to ensure valid OCR alphanumeric fixes are not falsely penalized as number corruption.
    """
    total_numbers = 0
    preserved_numbers = 0

    for pred, ref in zip(predictions, references):
        # Normalize alphanumeric OCR confusions around decimal point in reference
        ref_norm = re.sub(r"(^|[\s\(\[<])[oOdD](?=\.[0-9])", r"\g<1>0", ref)
        ref_norm = re.sub(r"(?<=\.)[oOdD](?=[0-9]|\b|$)", "0", ref_norm)

        ref_nums = RE_NUMBERS.findall(ref_norm)
        pred_nums = RE_NUMBERS.findall(pred)

        ref_counter = Counter(ref_nums)
        pred_counter = Counter(pred_nums)

        total_numbers += len(ref_nums)
        for num, count in ref_counter.items():
            preserved_numbers += min(count, pred_counter.get(num, 0))

    if total_numbers == 0:
        return 1.0  # Perfect preservation if no numbers existed
    return preserved_numbers / total_numbers


def compute_overcorrection_rate(predictions: List[str], clean_inputs: List[str]) -> float:
    """
    Calculate Overcorrection Rate (OR):
    Fraction of clean sentences that were erroneously modified by the model.
    """
    if not clean_inputs:
        return 0.0

    altered_count = 0
    for pred, clean in zip(predictions, clean_inputs):
        if unicodedata.normalize("NFC", pred) != unicodedata.normalize("NFC", clean):
            altered_count += 1

    return altered_count / len(clean_inputs)


def compute_diacritic_f1(predictions: List[str], references: List[str]) -> Dict[str, float]:
    """
    Calculate Precision, Recall, and F1 specifically on Thai diacritics and vowels.
    """
    tp = 0
    fp = 0
    fn = 0

    for pred, ref in zip(predictions, references):
        pred_diacritics = [c for c in unicodedata.normalize("NFC", pred) if c in THAI_DIACRITICS]
        ref_diacritics = [c for c in unicodedata.normalize("NFC", ref) if c in THAI_DIACRITICS]

        p_count = Counter(pred_diacritics)
        r_count = Counter(ref_diacritics)

        all_chars = set(p_count.keys()).union(set(r_count.keys()))
        for c in all_chars:
            matches = min(p_count[c], r_count[c])
            tp += matches
            fp += max(0, p_count[c] - matches)
            fn += max(0, r_count[c] - matches)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 1.0

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def compute_wilson_score_interval(
    successes: int,
    total: int,
    confidence: float = 0.95,
) -> Tuple[float, float]:
    """
    Calculate Wilson Score Interval for a binomial proportion.
    Used for reporting Overcorrection Rate (OR) and Digit Preservation Rate (DPR).
    Returns (lower_bound, upper_bound).
    """
    if total <= 0:
        return (0.0, 0.0)

    # Standard normal quantile z for confidence levels
    if abs(confidence - 0.95) < 1e-4:
        z = 1.959963984540054
    elif abs(confidence - 0.90) < 1e-4:
        z = 1.6448536269514722
    elif abs(confidence - 0.99) < 1e-4:
        z = 2.5758293035489004
    else:
        z = 1.959963984540054

    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) / total) + (z2 / (4.0 * total * total)))) / denom

    if successes == 0:
        lower = 0.0
    else:
        lower = max(0.0, center - margin)

    if successes == total:
        upper = 1.0
    else:
        upper = min(1.0, center + margin)

    return (lower, upper)


def cluster_bootstrap_ci(
    doc_records: List[List[Tuple[str, str, str]]],
    n_resamples: int = 10000,
    confidence: float = 0.95,
    seed: int = 42,
    strip_whitespace: bool = False,
) -> Dict[str, float]:
    """
    Document-level cluster bootstrap for Relative CER Reduction (%).
    Each element in doc_records represents a document, containing list of (raw, restored, ref) tuples.
    Returns:
      {
        "point_estimate": float,
        "ci_lower": float,
        "ci_upper": float,
      }
    """
    if not doc_records:
        return {"point_estimate": 0.0, "ci_lower": 0.0, "ci_upper": 0.0}

    all_raw = [line[0] for doc in doc_records for line in doc]
    all_res = [line[1] for doc in doc_records for line in doc]
    all_ref = [line[2] for doc in doc_records for line in doc]
    point_estimate = compute_relative_cer_reduction(all_raw, all_res, all_ref, strip_whitespace)

    n_docs = len(doc_records)
    rng = np.random.RandomState(seed)

    # Precompute per-doc edits to make 10,000 resamples instantaneous
    doc_edits = []
    for doc in doc_records:
        doc_raw_edits = 0
        doc_res_edits = 0
        for raw, res, ref in doc:
            r_n = unicodedata.normalize("NFC", ref)
            raw_n = unicodedata.normalize("NFC", raw)
            res_n = unicodedata.normalize("NFC", res)
            if strip_whitespace:
                r_n = re.sub(r"\s+", "", r_n)
                raw_n = re.sub(r"\s+", "", raw_n)
                res_n = re.sub(r"\s+", "", res_n)
            doc_raw_edits += levenshtein_distance(raw_n, r_n)
            doc_res_edits += levenshtein_distance(res_n, r_n)
        doc_edits.append((doc_raw_edits, doc_res_edits))

    doc_edits_arr = np.array(doc_edits, dtype=np.int64)

    sampled_indices = rng.choice(n_docs, size=(n_resamples, n_docs), replace=True)
    sampled_sums = doc_edits_arr[sampled_indices].sum(axis=1)  # shape (n_resamples, 2)
    raw_sums = sampled_sums[:, 0]
    res_sums = sampled_sums[:, 1]

    valid_mask = raw_sums > 0
    reductions = np.zeros(n_resamples, dtype=np.float64)
    reductions[valid_mask] = ((raw_sums[valid_mask] - res_sums[valid_mask]) / raw_sums[valid_mask]) * 100.0

    alpha = 1.0 - confidence
    lower_pct = (alpha / 2.0) * 100.0
    upper_pct = (1.0 - alpha / 2.0) * 100.0

    ci_lower = float(np.percentile(reductions, lower_pct))
    ci_upper = float(np.percentile(reductions, upper_pct))

    return {
        "point_estimate": point_estimate,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
    }


def paired_cluster_bootstrap_ci(
    doc_records: List[List[Tuple[str, str, str]]],
    n_resamples: int = 10000,
    confidence: float = 0.95,
    seed: int = 42,
    strip_whitespace: bool = False,
) -> Dict[str, float]:
    """
    Paired document-level cluster bootstrap for (Config A Relative Reduction - Config 1.5 Relative Reduction).
    Each element in doc_records represents a document, containing list of (pred_A, pred_1_5, ref) tuples.
    Returns:
      {
        "point_estimate": float, # relative reduction difference (A - 1.5)
        "ci_lower": float,
        "ci_upper": float,
      }
    """
    if not doc_records:
        return {"point_estimate": 0.0, "ci_lower": 0.0, "ci_upper": 0.0}

    doc_edits = []
    for doc in doc_records:
        doc_ref_len = 0
        doc_a_edits = 0
        doc_1_5_edits = 0
        for p_a, p_1_5, ref in doc:
            r_n = unicodedata.normalize("NFC", ref)
            a_n = unicodedata.normalize("NFC", p_a)
            b_n = unicodedata.normalize("NFC", p_1_5)
            if strip_whitespace:
                r_n = re.sub(r"\s+", "", r_n)
                a_n = re.sub(r"\s+", "", a_n)
                b_n = re.sub(r"\s+", "", b_n)
            doc_ref_len += len(r_n)
            doc_a_edits += levenshtein_distance(a_n, r_n)
            doc_1_5_edits += levenshtein_distance(b_n, r_n)
        doc_edits.append((doc_ref_len, doc_a_edits, doc_1_5_edits))

    doc_edits_arr = np.array(doc_edits, dtype=np.int64)
    total_a_edits = int(doc_edits_arr[:, 1].sum())
    total_1_5_edits = int(doc_edits_arr[:, 2].sum())

    # Point estimate of relative improvement of A over 1.5
    point_estimate = ((total_1_5_edits - total_a_edits) / total_1_5_edits * 100.0) if total_1_5_edits > 0 else 0.0

    n_docs = len(doc_records)
    rng = np.random.RandomState(seed)
    sampled_indices = rng.choice(n_docs, size=(n_resamples, n_docs), replace=True)
    sampled_sums = doc_edits_arr[sampled_indices].sum(axis=1)  # shape (n_resamples, 3)
    a_sums = sampled_sums[:, 1]
    b_sums = sampled_sums[:, 2]

    deltas = np.zeros(n_resamples, dtype=np.float64)
    valid_b = b_sums > 0
    deltas[valid_b] = ((b_sums[valid_b] - a_sums[valid_b]) / b_sums[valid_b]) * 100.0

    alpha = 1.0 - confidence
    lower_pct = (alpha / 2.0) * 100.0
    upper_pct = (1.0 - alpha / 2.0) * 100.0

    ci_lower = float(np.percentile(deltas, lower_pct))
    ci_upper = float(np.percentile(deltas, upper_pct))

    return {
        "point_estimate": point_estimate,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
    }
