"""
Aligns OpenThai2.0-OCR-Text lines with Ground Truth for the 20 In-Domain Documents.
Computes:
- Consolidated Raw CER (Preserved & Stripped)
- Domain-specific Raw CER
- Tests the Early Pivot Gate Condition:
  - Case A: Raw CER < 2.0% -> Early Pivot
  - Case B: Gray Zone 2.0% - 3.0% -> Residual Cat D+E check
  - Case C: Raw CER > 3.0% -> Proceed with Fine-Tuning
"""

import sys
import os
import json
import unicodedata
from pathlib import Path
from typing import List, Tuple
import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from eval_metrics import levenshtein_distance, compute_cer

# 1. Load CSV cache
CACHE_FILE = PROJECT_ROOT / "data" / "openthai_20docs_cache.csv"
df_cache = pd.read_csv(CACHE_FILE)

# 2. Load 20 In-Domain Benchmark Samples with GT
BENCHMARK_FILE = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
with open(BENCHMARK_FILE, "r", encoding="utf-8") as f:
    docs = json.load(f)

# 3. Monotonic Line Alignment per document
aligned_pairs = []
domain_pairs = {"Government": [], "Finance": [], "Retail_Receipt": [], "Academic_General": []}

for doc in docs:
    doc_id = doc["id"]
    domain = doc["domain"]
    gt_text = doc["ground_truth"]
    
    # Ground Truth clean lines
    gt_lines = [l.strip() for l in gt_text.splitlines() if l.strip() and not l.startswith("<") and not l.endswith(">")]
    
    # OCR lines from OpenThai2.0
    ocr_lines = df_cache[df_cache["doc_id"] == doc_id]["text"].dropna().tolist()
    ocr_lines = [str(l).strip() for l in ocr_lines if str(l).strip()]
    
    if not gt_lines or not ocr_lines:
        continue
        
    # Best-match matching with similarity floor
    # We match each GT line to the best OCR line
    for gt in gt_lines:
        if len(gt) < 6:
            continue
        best_ocr = None
        best_sim = 0.0
        for ocr in ocr_lines:
            # Length diff filter <= 25%
            max_len = max(len(gt), len(ocr))
            if abs(len(gt) - len(ocr)) / max_len > 0.35:
                continue
            dist = levenshtein_distance(unicodedata.normalize("NFC", ocr), unicodedata.normalize("NFC", gt))
            sim = 1.0 - (dist / max_len)
            if sim > best_sim:
                best_sim = sim
                best_ocr = ocr
                
        if best_ocr is not None and best_sim >= 0.55:
            pair = {"doc_id": doc_id, "domain": domain, "ocr": best_ocr, "gt": gt, "sim": best_sim}
            aligned_pairs.append(pair)
            domain_pairs[domain].append(pair)

print("=" * 70)
print(f"OPENTHAI2.0-OCR-TEXT ALIGNMENT & RAW CER EVALUATION ({len(aligned_pairs)} ALIGNED LINES)")
print("=" * 70)

ocrs = [p["ocr"] for p in aligned_pairs]
gts = [p["gt"] for p in aligned_pairs]

raw_cer_preserved = compute_cer(ocrs, gts, strip_whitespace=False)
raw_cer_stripped = compute_cer(ocrs, gts, strip_whitespace=True)

print(f"Consolidated Raw CER (Whitespace-preserved): {raw_cer_preserved * 100:.2f}%")
print(f"Consolidated Raw CER (Whitespace-stripped):  {raw_cer_stripped * 100:.2f}%")

print("\n--- Domain Breakdown ---")
for dom, pairs in domain_pairs.items():
    if not pairs:
        continue
    d_ocrs = [p["ocr"] for p in pairs]
    d_gts = [p["gt"] for p in pairs]
    d_cer = compute_cer(d_ocrs, d_gts)
    print(f"  {dom:20s}: {len(pairs):4d} lines | Raw CER: {d_cer * 100:.2f}%")

# Early Pivot Decision Check
print("\n" + "=" * 70)
print("EARLY PIVOT DECISION EVALUATION (CORE_RULES.md: R10)")
print("=" * 70)
raw_cer_pct = raw_cer_preserved * 100

if raw_cer_pct < 2.0:
    print(f"Raw CER {raw_cer_pct:.2f}% < 2.0% -> Case A: DEFINITE PIVOT to Normalizer + Guard!")
elif 2.0 <= raw_cer_pct <= 3.0:
    print(f"Raw CER {raw_cer_pct:.2f}% in Gray Zone (2.0% - 3.0%) -> Case B: Check Neural-Demanding Ratio.")
else:
    print(f"Raw CER {raw_cer_pct:.2f}% > 3.0% -> Case C: PROCEED WITH BYT5 CONTINUAL FINE-TUNING!")
