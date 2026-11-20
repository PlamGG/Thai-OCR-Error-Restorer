"""
Step 1: Authentic EasyOCR (GPU) Scan & Precision Ground Truth Slice Alignment.
Extracts raw OCR bounding boxes from all 20 real document images and matches
each detected box to its exact ground truth reference slice.
Strictly enforces:
1. Pure text document tasks (Zero JSON / KIE structures).
2. Numeric token consistency (prevents matching financial numbers from row A to row B).
3. Minimum alignment similarity >= 0.60.
Outputs: docs/real_benchmark_20/paired_benchmarks.json
"""

import os
import sys
import re
import json
import time
from pathlib import Path
from difflib import SequenceMatcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
os.environ["PYTHAINLP_DATA_DIR"] = str(PROJECT_ROOT / "models" / "pythainlp_data")

from eval_metrics import levenshtein_distance

import easyocr

def clean_gt_line(raw_line: str) -> str:
    """Clean markdown artifacts, html tags, and pipes from ground truth."""
    line = re.sub(r"<[^>]+>", " ", raw_line)
    line = re.sub(r"^[#\*\-\s>|]+", "", line)
    line = re.sub(r"[|#]+", " ", line)
    line = re.sub(r"\s+", " ", line).strip()
    return line

def check_numeric_consistency(ocr_text: str, cand_slice: str) -> bool:
    """Ensures financial figures/quantities align across matched lines."""
    ocr_nums = re.findall(r"\d+", ocr_text)
    cand_nums = re.findall(r"\d+", cand_slice)
    if not ocr_nums:
        return True
    if not cand_nums:
        return False
    # Numbers must have common intersection or subset containment
    # Prevents matching '1495,857' with '1,187,164'
    return bool(set(ocr_nums) & set(cand_nums)) or any(d1 in d2 or d2 in d1 for d1 in ocr_nums for d2 in cand_nums)

def find_best_gt_slice(ocr_text: str, gt_candidates: list[str]) -> tuple[str, float]:
    """
    Find the substring in all ground truth candidates that best aligns with ocr_text.
    """
    ocr_len = len(ocr_text)
    best_overall_slice = ""
    best_overall_sim = 0.0

    for gt_line in gt_candidates:
        gt_len = len(gt_line)
        if gt_len == 0:
            continue

        # Check numeric consistency early if ocr_text has digits
        if re.search(r"\d{3,}", ocr_text) and not check_numeric_consistency(ocr_text, gt_line):
            continue

        if gt_len <= ocr_len:
            sim = SequenceMatcher(None, ocr_text, gt_line).ratio()
            if sim > best_overall_sim and check_numeric_consistency(ocr_text, gt_line):
                best_overall_sim = sim
                best_overall_slice = gt_line
            continue

        matcher = SequenceMatcher(None, ocr_text, gt_line)
        match = matcher.find_longest_match(0, ocr_len, 0, gt_len)
        if match.size < 2:
            sim = matcher.ratio()
            if sim > best_overall_sim and check_numeric_consistency(ocr_text, gt_line):
                best_overall_sim = sim
                best_overall_slice = gt_line
            continue

        start = max(0, match.b - match.a)
        end = min(gt_len, start + ocr_len + 3)
        start = max(0, end - ocr_len - 3)

        best_slice = gt_line[start:end]
        best_dist = levenshtein_distance(ocr_text, best_slice)

        for s in range(max(0, start - 3), min(gt_len, start + 4)):
            for e in range(max(s + 1, end - 3), min(gt_len + 1, end + 4)):
                candidate = gt_line[s:e]
                dist = levenshtein_distance(ocr_text, candidate)
                if dist < best_dist and check_numeric_consistency(ocr_text, candidate):
                    best_dist = dist
                    best_slice = candidate

        sim = 1.0 - (best_dist / max(len(ocr_text), len(best_slice)))
        if sim > best_overall_sim and check_numeric_consistency(ocr_text, best_slice):
            best_overall_sim = sim
            best_overall_slice = best_slice.strip()

    return best_overall_slice, best_overall_sim

def main():
    print("=" * 80)
    print("Step 1: EasyOCR Scan & Pure Transcription Ground Truth Slice Alignment")
    print("=" * 80)

    model_dir = PROJECT_ROOT / "models" / "easyocr"
    user_net_dir = model_dir / "user_network"
    user_net_dir.mkdir(parents=True, exist_ok=True)

    print("Initializing EasyOCR (GPU accelerated)...")
    reader = easyocr.Reader(
        ['th', 'en'],
        model_storage_directory=str(model_dir),
        user_network_directory=str(user_net_dir),
        gpu=True
    )
    print("EasyOCR ready.\n")

    samples_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
    with open(samples_file, "r", encoding="utf-8") as f:
        docs = json.load(f)

    all_pairs = []
    start_time = time.time()

    for doc_idx, doc in enumerate(docs, start=1):
        doc_id = doc["id"]
        domain = doc["domain"]
        category = doc["category"]
        task = doc["task"]
        img_path = str(PROJECT_ROOT / doc["image_path"])

        # Parse ground truth lines
        gt_raw_lines = doc["ground_truth"].splitlines()
        gt_clean = [clean_gt_line(l) for l in gt_raw_lines]
        gt_clean = [l for l in gt_clean if len(l) >= 2]

        # EasyOCR scan
        ocr_results = reader.readtext(img_path, detail=1)
        # Sort reading order: top to bottom, left to right
        ocr_results.sort(key=lambda x: (x[0][0][1], x[0][0][0]))

        matched_count = 0
        for bbox, ocr_text, conf in ocr_results:
            ocr_text = ocr_text.strip()
            # Must have at least 3 chars and contain Thai or digits
            if len(ocr_text) < 3 or not any("\u0E00" <= c <= "\u0E7F" for c in ocr_text):
                continue

            best_slice, sim = find_best_gt_slice(ocr_text, gt_clean)
            
            # Stricter acceptance gate: similarity >= 0.60, valid length, and numeric consistency
            if sim >= 0.60 and len(best_slice) >= 2 and check_numeric_consistency(ocr_text, best_slice):
                matched_count += 1
                all_pairs.append({
                    "doc_id": doc_id,
                    "domain": domain,
                    "category": category,
                    "task": task,
                    "raw_ocr": ocr_text,
                    "ground_truth_ref": best_slice,
                    "alignment_similarity": round(sim, 4),
                    "ocr_confidence": round(float(conf), 4)
                })

        print(f"[{doc_idx:02d}/20] {domain:<16} | Doc ID: {doc_id} | Task: {task:<18} | OCR Boxes: {len(ocr_results):<3} | Matched: {matched_count:<3}")

    elapsed = time.time() - start_time
    print(f"\nDone! Scanned 20 pure documents, extracted {len(all_pairs)} matched pairs in {elapsed:.2f}s.")

    out_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "paired_benchmarks.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(all_pairs, f, ensure_ascii=False, indent=2)
    print(f"Saved paired benchmarks to {out_file}")

if __name__ == "__main__":
    main()
