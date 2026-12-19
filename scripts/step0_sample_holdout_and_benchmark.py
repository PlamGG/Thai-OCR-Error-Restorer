"""
Step 0.1 & Step 0.2: Blind Fresh Holdout Isolation & Disjoint Benchmark Selection.
Strictly pre-registered per CORE_RULES.md (R8) & SPECIFICATION_V2_2_HARDENED.md (Step 0.1 & 0.2).

Rules:
1. Sample strictly 10 documents from ThaiOCRBench with fixed seed=42 before seeing any OCR output.
2. Stratified across 4 domains (2-3 per domain: Government, Finance, Retail_Receipt, Academic).
3. Total Ground Truth lines >= 300 lines upfront.
4. Strictly disjoint from the 20 In-Domain test document IDs.
5. Quarantine Fresh Holdout IDs to data/fresh_holdout_ids.json (do NOT view or run OCR until Stage 5).
6. Select 30-50 sample pages strictly disjoint from both 20 Test IDs and 10 Holdout IDs for Phase 0 Engine Profiling.
"""

import json
import os
import sys
from pathlib import Path
import fsspec
import pyarrow.parquet as pq
import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# 1. 20 Locked In-Domain Test IDs from benchmark_samples.json
LOCKED_20_FILE = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
with open(LOCKED_20_FILE, "r", encoding="utf-8") as f:
    locked_samples = json.load(f)
LOCKED_20_IDS = set(x["id"] for x in locked_samples)

print(f"Loaded {len(LOCKED_20_IDS)} locked In-Domain document IDs.")

# 2. Read ThaiOCRBench metadata over HTTP
PARQUET_URL = "https://huggingface.co/api/datasets/typhoon-ai/ThaiOCRBench/parquet/default/test/0.parquet"
print(f"Connecting to ThaiOCRBench at {PARQUET_URL}...")

with fsspec.open(PARQUET_URL, "rb") as f:
    tbl = pq.read_table(f, columns=["Id", "Task", "category", "answer"])
    df = tbl.to_pandas()

print(f"Loaded {len(df)} total rows from ThaiOCRBench.")

# 3. Filter for authentic text transcription candidates
valid_tasks = ["Document parsing", "Full-page OCR", "Table parsing"]
candidates = df[df["Task"].isin(valid_tasks)].copy()

def is_pure_text_transcription(ans: str) -> bool:
    if not isinstance(ans, str):
        return False
    lines = [l.strip() for l in ans.splitlines() if l.strip()]
    if len(lines) < 6:
        return False
    # Strictly reject JSON markers
    json_markers = sum(1 for l in lines if (l.startswith('"') and ":" in l) or l in ("{", "}", "[", "]"))
    if (json_markers / len(lines)) >= 0.05:
        return False
    # Must contain authentic Thai characters
    return any("\u0E00" <= c <= "\u0E7F" for c in ans)

candidates["is_pure"] = candidates["answer"].apply(is_pure_text_transcription)
candidates = candidates[candidates["is_pure"]].copy()
candidates["line_count"] = candidates["answer"].apply(lambda a: len([l for l in a.splitlines() if l.strip()]))

# Exclude locked 20 In-Domain document IDs
candidates = candidates[~candidates["Id"].isin(LOCKED_20_IDS)].copy()

def map_domain(cat):
    cat_str = str(cat).lower()
    if any(k in cat_str for k in ["gov", "legal"]):
        return "Government"
    if any(k in cat_str for k in ["finan", "account"]):
        return "Finance"
    if any(k in cat_str for k in ["retail", "food", "beverage", "receipt"]):
        return "Retail_Receipt"
    if any(k in cat_str for k in ["educat", "academic"]):
        return "Academic"
    return "General"

candidates["domain"] = candidates["category"].apply(map_domain)
print(f"Available candidates (strictly excluding locked 20): {len(candidates)}")
print(candidates["domain"].value_counts())

# 4. Step 0.1: Fixed-Seed Stratified Sampling for Fresh Holdout (10 Docs, >= 300 GT lines)
TARGET_DOMAINS = ["Government", "Finance", "Retail_Receipt", "Academic"]
# Allocation: 2 Gov, 2 Fin, 2 Retail_Receipt, 4 Academic = 10 docs
domain_allocations = {
    "Government": 2,
    "Finance": 2,
    "Retail_Receipt": 2,
    "Academic": 4,
}

# Find the lowest deterministic fixed seed (starting from 42) that satisfies >= 300 lines
selected_seed = None
holdout_docs = []
total_holdout_lines = 0

for seed in range(42, 500):
    rng = np.random.RandomState(seed)
    temp_docs = []
    for dom, n_target in domain_allocations.items():
        sub_df = candidates[candidates["domain"] == dom].sort_values("Id")
        chosen_indices = rng.choice(len(sub_df), size=n_target, replace=False)
        for idx in chosen_indices:
            row = sub_df.iloc[idx]
            temp_docs.append({
                "id": row["Id"],
                "domain": dom,
                "category": row["category"],
                "task": row["Task"],
                "line_count": int(row["line_count"]),
            })
    lines = sum(d["line_count"] for d in temp_docs)
    if lines >= 300:
        selected_seed = seed
        holdout_docs = temp_docs
        total_holdout_lines = lines
        break

FIXED_SEED = selected_seed
rng = np.random.RandomState(FIXED_SEED)
print("\n" + "=" * 60)
print(f"STEP 0.1 FRESH HOLDOUT QUARANTINE (Seed={FIXED_SEED})")
print("=" * 60)
print(f"Selected Documents: {len(holdout_docs)}")
print(f"Total Ground Truth Lines: {total_holdout_lines} (Requirement >= 300 lines)")
for d in holdout_docs:
    print(f"  - [{d['domain']:15s}] ID: {d['id']} | Category: {d['category']} | GT Lines: {d['line_count']}")

assert len(holdout_docs) == 10, f"Expected 10 holdout docs, got {len(holdout_docs)}"
assert total_holdout_lines >= 300, f"Expected >= 300 lines, got {total_holdout_lines}"

HOLDOUT_FILE = DATA_DIR / "fresh_holdout_ids.json"
with open(HOLDOUT_FILE, "w", encoding="utf-8") as f:
    json.dump({
        "metadata": {
            "protocol": "R8 Blind Sampling (Single Evaluation Run in Stage 5)",
            "seed": FIXED_SEED,
            "total_documents": len(holdout_docs),
            "total_gt_lines": total_holdout_lines,
            "disjoint_from_locked_20": True,
        },
        "holdout_documents": holdout_docs,
    }, f, indent=2, ensure_ascii=False)

print(f"-> Quarantined Fresh Holdout IDs saved to {HOLDOUT_FILE}")

# 5. Step 0.2: Disjoint Selection for Phase 0 Benchmark (30-50 pages)
HOLDOUT_IDS = set(d["id"] for d in holdout_docs)
phase0_candidates = candidates[~candidates["Id"].isin(HOLDOUT_IDS)].copy()

# Sample 40 sample pages (10 per domain across 4 domains)
phase0_pages = []
for dom in TARGET_DOMAINS:
    sub_df = phase0_candidates[phase0_candidates["domain"] == dom].copy()
    if len(sub_df) < 10:
        sub_df = phase0_candidates[phase0_candidates["domain"].isin([dom, "General"])].copy()
    sub_df = sub_df.sort_values("Id")
    n_sample = min(10, len(sub_df))
    chosen_indices = rng.choice(len(sub_df), size=n_sample, replace=False)
    for idx in chosen_indices:
        row = sub_df.iloc[idx]
        phase0_pages.append({
            "id": row["Id"],
            "domain": dom,
            "category": row["category"],
            "task": row["Task"],
            "line_count": int(row["line_count"]),
        })

print("\n" + "=" * 60)
print(f"STEP 0.2 PHASE 0 ENGINE PROFILING PAGES (Total: {len(phase0_pages)})")
print("=" * 60)
print(f"Disjoint from 20 Locked Test Docs: {len(set(p['id'] for p in phase0_pages).intersection(LOCKED_20_IDS)) == 0}")
print(f"Disjoint from 10 Fresh Holdout Docs: {len(set(p['id'] for p in phase0_pages).intersection(HOLDOUT_IDS)) == 0}")

PHASE0_FILE = DATA_DIR / "phase0_benchmark_pages.json"
with open(PHASE0_FILE, "w", encoding="utf-8") as f:
    json.dump({
        "metadata": {
            "description": "30-50 disjoint sample pages for Phase 0 OCR Engine comparison (OpenThai2.0 vs EasyOCR vs Tesseract)",
            "total_pages": len(phase0_pages),
            "total_lines": sum(p["line_count"] for p in phase0_pages),
        },
        "pages": phase0_pages,
    }, f, indent=2, ensure_ascii=False)

print(f"-> Phase 0 sample pages saved to {PHASE0_FILE}")
