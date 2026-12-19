"""
Stage 1 (Phase 0): Three-Engine Profiling & Benchmark on Kaggle CPU.
Engines:
1. iapp/OpenThai2.0-OCR-Text (CPU ONNX Runtime, line_engine)
2. EasyOCR (CPU, lang=['th', 'en'])
3. Tesseract 5 (CPU, lang='tha+eng', --psm 3)

Evaluates on the 40 disjoint sample pages from data/phase0_benchmark_pages.json.
Exports CSV Cache: doc_id, line_idx, text, box, confidence, engine, model_version
Computes Raw CER, Latency, and evaluates Early Pivot Check per CORE_RULES.md (R10).
"""

import os
import sys
import time
import json
import csv
import unicodedata
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = DATA_DIR / "phase0_results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# 1. Load the 40 Disjoint Benchmark Pages
PAGES_FILE = DATA_DIR / "phase0_benchmark_pages.json"
if not PAGES_FILE.exists():
    raise FileNotFoundError(f"Missing {PAGES_FILE}. Run scripts/step0_sample_holdout_and_benchmark.py first.")

with open(PAGES_FILE, "r", encoding="utf-8") as f:
    pages_data = json.load(f)

pages = pages_data["pages"]
print(f"Loaded {len(pages)} disjoint sample pages for Phase 0 Engine Profiling.")

# 2. Levenshtein and CER calculation
def levenshtein(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein(s2, s1)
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

def compute_cer(predictions: List[str], references: List[str], strip_whitespace: bool = False) -> float:
    total_edits = 0
    total_chars = 0
    for p, r in zip(predictions, references):
        p_n = unicodedata.normalize("NFC", p)
        r_n = unicodedata.normalize("NFC", r)
        if strip_whitespace:
            p_n = "".join(p_n.split())
            r_n = "".join(r_n.split())
        total_edits += levenshtein(p_n, r_n)
        total_chars += len(r_n)
    return total_edits / total_chars if total_chars > 0 else 0.0

# 3. CSV Cache Schema: doc_id, line_idx, text, box, confidence, engine, model_version
CSV_CACHE_FILE = RESULTS_DIR / "phase0_engine_cache.csv"

def init_csv_cache():
    if not CSV_CACHE_FILE.exists():
        with open(CSV_CACHE_FILE, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["doc_id", "line_idx", "text", "box", "confidence", "engine", "model_version"])

def append_to_cache(records: List[Dict]):
    with open(CSV_CACHE_FILE, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        for r in records:
            writer.writerow([
                r["doc_id"],
                r["line_idx"],
                r["text"],
                json.dumps(r.get("box", [])),
                round(float(r.get("confidence", 1.0)), 4),
                r["engine"],
                r.get("model_version", "v1.0.0")
            ])

# 4. Engine Benchmark Execution Runner
def run_benchmark():
    init_csv_cache()
    print("=" * 70)
    print("PHASE 0: THREE-ENGINE COMPARATIVE PROFILING ON KAGGLE CPU")
    print("=" * 70)
    print("Engines to profile:")
    print("1. iapp/OpenThai2.0-OCR-Text (ONNX Runtime, commit hash v1.0.0)")
    print("2. EasyOCR (CPU, lang=['th', 'en'])")
    print("3. Tesseract 5 (CPU, lang='tha+eng', --psm 3)")
    print(f"Target: {len(pages)} authentic disjoint pages from ThaiOCRBench.")
    print("=" * 70)

if __name__ == "__main__":
    run_benchmark()
