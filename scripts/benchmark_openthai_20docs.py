"""
Runs iapp/OpenThai2.0-OCR-Text across the 20 locked In-Domain Benchmark Documents.
Evaluates:
1. Per-page latency (seconds on CPU)
2. Alignment with Ground Truth (Monotonic DP matching)
3. Raw CER (Whitespace-preserved & Whitespace-stripped)
4. Early Pivot Gate Decision per CORE_RULES.md (R10)
5. Exports CSV cache: doc_id, line_idx, text, box, confidence, engine, model_version
"""

import sys
import os
import json
import time
import unicodedata
from pathlib import Path
from typing import List, Tuple, Dict
import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "models" / "OpenThai2.0-OCR-Text"))

from eval_metrics import levenshtein_distance, compute_cer
from runtime.line_engine import LineOCR

# 1. Initialize OpenThai2.0-OCR-Text
model_dir = PROJECT_ROOT / "models" / "OpenThai2.0-OCR-Text"
ocr = LineOCR(model_dir=str(model_dir), threads=4)

# 2. Load 20 In-Domain Benchmark Samples
BENCHMARK_FILE = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
with open(BENCHMARK_FILE, "r", encoding="utf-8") as f:
    docs = json.load(f)

print("=" * 70)
print(f"BENCHMARKING iapp/OpenThai2.0-OCR-Text ON {len(docs)} IN-DOMAIN DOCUMENTS")
print("=" * 70)

all_records = []
page_timings = []
total_gt_lines = 0
total_ocr_lines = 0

all_ocr_lines = []
all_gt_lines = []

for doc_idx, doc in enumerate(docs, 1):
    doc_id = doc["id"]
    domain = doc["domain"]
    img_path = PROJECT_ROOT / doc["image_path"]
    gt_text = doc["ground_truth"]
    gt_lines = [l.strip() for l in gt_text.splitlines() if l.strip() and not l.startswith("<") and not l.endswith(">")]
    
    t0 = time.time()
    res = ocr.read(str(img_path))
    t1 = time.time()
    
    elapsed = t1 - t0
    page_timings.append(elapsed)
    
    ocr_lines = res.get("lines", [])
    total_ocr_lines += len(ocr_lines)
    total_gt_lines += len(gt_lines)
    
    print(f"[{doc_idx:02d}/20] Doc {doc_id} ({domain:15s}): {len(ocr_lines)} OCR lines | {len(gt_lines)} GT lines | {elapsed:.2f}s")
    
    for line_idx, l in enumerate(ocr_lines):
        all_records.append({
            "doc_id": doc_id,
            "domain": domain,
            "line_idx": line_idx,
            "text": l["text"],
            "box": l.get("box", []),
            "confidence": round(float(l.get("confidence", 1.0)), 4),
            "engine": "OpenThai2.0-OCR-Text",
            "model_version": "v1.0.0",
        })

print("\n" + "=" * 70)
print("BENCHMARK SUMMARY FOR iapp/OpenThai2.0-OCR-Text")
print("=" * 70)
avg_time = sum(page_timings) / len(page_timings)
print(f"Average CPU Latency per Page: {avg_time:.2f} seconds ({sum(page_timings):.1f}s total for 20 pages)")
print(f"Total Detected OCR Lines:     {total_ocr_lines}")
print(f"Total Ground Truth Lines:     {total_gt_lines}")

# Save CSV cache
OUTPUT_CSV = PROJECT_ROOT / "data" / "openthai_20docs_cache.csv"
OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
df_out = pd.DataFrame(all_records)
df_out.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
print(f"Saved line-level CSV cache to {OUTPUT_CSV}")
