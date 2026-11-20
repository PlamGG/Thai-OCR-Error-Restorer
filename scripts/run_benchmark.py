"""
Offline Benchmark Runner for DuckerOCR-Restore-Thai (CTranslate2 INT8 on CPU)
Evaluates comparative metrics across baselines:
1. Raw OCR (Uncorrected)
2. PyThaiNLP normalize()
3. DuckerOCR-Restore-Thai (Stage 1 + Risk Router + ByT5 INT8 + Semantic Guard)
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import ctranslate2
import pandas as pd
import pythainlp
from transformers import AutoTokenizer

# Add src to sys.path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from stage1_normalizer import Stage1Normalizer
from risk_router import RiskProxyRouter
from semantic_guard import SemanticGuard
from eval_metrics import (
    compute_cer,
    compute_dpr,
    compute_overcorrection_rate,
    compute_diacritic_f1,
)


def load_dataset(file_path: str, limit: int = None) -> List[Dict]:
    """Load test pairs from JSONL."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Evaluation dataset not found: {file_path}")

    pairs = []
    with open(file_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if limit and idx >= limit:
                break
            if line.strip():
                pairs.append(json.loads(line.strip()))
    return pairs


def run_benchmark(
    dataset_path: str,
    model_dir: str,
    limit: int = None,
    batch_size: int = 16,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Execute comparative benchmark on CPU."""
    pairs = load_dataset(dataset_path, limit)
    corruptions = [x["corrupted"] for x in pairs]
    references = [x["clean"] for x in pairs]
    n_samples = len(pairs)

    print("=" * 80)
    print(f"OFFLINE BENCHMARK RUNNER (N = {n_samples:,} samples | CPU CTranslate2 INT8)")
    print(f"Dataset: {dataset_path}")
    print(f"Model  : {model_dir}")
    print("=" * 80)

    # --------------------------------------------------------------------------
    # 1. Baseline 1: Raw OCR (Uncorrected)
    # --------------------------------------------------------------------------
    t0 = time.time()
    preds_raw = list(corruptions)
    t_raw = time.time() - t0

    cer_raw = compute_cer(preds_raw, references)
    dpr_raw = compute_dpr(preds_raw, references)
    clean_pairs_mask = [c == r for c, r in zip(corruptions, references)]
    clean_inputs = [c for c, is_clean in zip(corruptions, clean_pairs_mask) if is_clean]
    clean_preds_raw = [p for p, is_clean in zip(preds_raw, clean_pairs_mask) if is_clean]
    or_raw = compute_overcorrection_rate(clean_preds_raw, clean_inputs)
    dia_raw = compute_diacritic_f1(preds_raw, references)

    res_raw = {
        "Method": "Raw OCR (Uncorrected)",
        "CER (%)": cer_raw * 100,
        "CER Reduction (%)": 0.00,
        "DPR (%)": dpr_raw * 100,
        "Overcorrection (%)": or_raw * 100,
        "Diacritic F1": dia_raw["f1"],
        "Latency (ms/line)": (t_raw / max(1, n_samples)) * 1000,
    }

    # --------------------------------------------------------------------------
    # 2. Baseline 2: PyThaiNLP normalize()
    # --------------------------------------------------------------------------
    t0 = time.time()
    preds_pythai = [pythainlp.util.normalize(s) for s in corruptions]
    t_pythai = time.time() - t0

    cer_pythai = compute_cer(preds_pythai, references)
    cer_red_pythai = ((cer_raw - cer_pythai) / max(1e-6, cer_raw)) * 100
    dpr_pythai = compute_dpr(preds_pythai, references)
    clean_preds_pythai = [p for p, is_clean in zip(preds_pythai, clean_pairs_mask) if is_clean]
    or_pythai = compute_overcorrection_rate(clean_preds_pythai, clean_inputs)
    dia_pythai = compute_diacritic_f1(preds_pythai, references)

    res_pythai = {
        "Method": "PyThaiNLP normalize()",
        "CER (%)": cer_pythai * 100,
        "CER Reduction (%)": cer_red_pythai,
        "DPR (%)": dpr_pythai * 100,
        "Overcorrection (%)": or_pythai * 100,
        "Diacritic F1": dia_pythai["f1"],
        "Latency (ms/line)": (t_pythai / max(1, n_samples)) * 1000,
    }

    # --------------------------------------------------------------------------
    # 3. Proposed: DuckerOCR-Restore-Thai (Pipeline)
    # --------------------------------------------------------------------------
    print("\nLoading CTranslate2 INT8 model and tokenizer...")
    stage1 = Stage1Normalizer()
    router = RiskProxyRouter()
    guard = SemanticGuard()

    translator = ctranslate2.Translator(model_dir, device="cpu", compute_type="int8")
    tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")

    preds_ours = []
    zone_stats = {"Zone 1 (Bypass)": 0, "Zone 2 (Restored)": 0, "Fallback": 0}

    print(f"Running inference on {n_samples} items (Batch Size = {batch_size})...")
    t0 = time.time()

    for idx in range(0, n_samples, batch_size):
        b_raw = corruptions[idx : idx + batch_size]
        b_ref = references[idx : idx + batch_size]

        # Stage 1: Unicode Normalization & Ghost Spacing Defrag
        b_s1 = [stage1.normalize_unicode(text) for text in b_raw]

        # Risk Router: Assess risk zones
        b_routes = [router.compute_risk_score(text) for text in b_s1]

        # Determine which items need ByT5 inference
        needs_inference_indices = []
        token_batches = []
        for i, assessment in enumerate(b_routes):
            if assessment.zone == "ZONE_1":
                # Clean Bypass (100% Identity)
                pass
            else:
                needs_inference_indices.append(i)
                # Append EOS token '</s>' to ensure proper decoding termination
                tokens = tokenizer.tokenize(b_s1[i]) + ["</s>"]
                token_batches.append(tokens)

        # Batch translate with ByT5 CTranslate2
        decoded_map = {}
        if token_batches:
            translations = translator.translate_batch(
                token_batches,
                max_decoding_length=256,
                beam_size=2,
            )
            for orig_idx, trans in zip(needs_inference_indices, translations):
                hyp = trans.hypotheses[0]
                token_ids = tokenizer.convert_tokens_to_ids(hyp)
                pred_text = tokenizer.decode(token_ids, skip_special_tokens=True)
                decoded_map[orig_idx] = pred_text

        # Semantic Guard Validation
        for i, assessment in enumerate(b_routes):
            s1_text = b_s1[i]
            if assessment.zone == "ZONE_1":
                preds_ours.append(s1_text)
                zone_stats["Zone 1 (Bypass)"] += 1
            else:
                pred_neural = decoded_map.get(i, s1_text)
                guard_res = guard.validate(s1_text, pred_neural)
                preds_ours.append(guard_res.final_text)
                if guard_res.passed:
                    zone_stats["Zone 2 (Restored)"] += 1
                else:
                    zone_stats["Fallback"] += 1

    t_ours = time.time() - t0

    cer_ours = compute_cer(preds_ours, references)
    cer_red_ours = ((cer_raw - cer_ours) / max(1e-6, cer_raw)) * 100
    dpr_ours = compute_dpr(preds_ours, references)
    clean_preds_ours = [p for p, is_clean in zip(preds_ours, clean_pairs_mask) if is_clean]
    or_ours = compute_overcorrection_rate(clean_preds_ours, clean_inputs)
    dia_ours = compute_diacritic_f1(preds_ours, references)

    res_ours = {
        "Method": "DuckerOCR-Restore-Thai (Ours)",
        "CER (%)": cer_ours * 100,
        "CER Reduction (%)": cer_red_ours,
        "DPR (%)": dpr_ours * 100,
        "Overcorrection (%)": or_ours * 100,
        "Diacritic F1": dia_ours["f1"],
        "Latency (ms/line)": (t_ours / max(1, n_samples)) * 1000,
    }

    # --------------------------------------------------------------------------
    # 4. Format and Print Results Tables
    # --------------------------------------------------------------------------
    cols = [
        "Method",
        "CER (%)",
        "CER Reduction (%)",
        "DPR (%)",
        "Overcorrection (%)",
        "Diacritic F1",
        "Latency (ms/line)",
    ]
    df_results = pd.DataFrame([res_raw, res_pythai, res_ours])[cols]

    df_safety = pd.DataFrame([
        {
            "Pipeline Action": "Zone 1: Clean Bypass (Zero Latency)",
            "Count": zone_stats["Zone 1 (Bypass)"],
            "Ratio (%)": (zone_stats["Zone 1 (Bypass)"] / max(1, n_samples)) * 100,
        },
        {
            "Pipeline Action": "Zone 2: ByT5 Restored & Guard Approved",
            "Count": zone_stats["Zone 2 (Restored)"],
            "Ratio (%)": (zone_stats["Zone 2 (Restored)"] / max(1, n_samples)) * 100,
        },
        {
            "Pipeline Action": "Zone 3/4: Safety Guard Fallback (Reverted to S1)",
            "Count": zone_stats["Fallback"],
            "Ratio (%)": (zone_stats["Fallback"] / max(1, n_samples)) * 100,
        },
    ])

    print("\n" + "=" * 80)
    print("TABLE 1: COMPARATIVE BENCHMARK EVALUATION (OFFLINE CPU RUNNER)")
    print("=" * 80)
    print(df_results.to_string(index=False))

    print("\n" + "=" * 80)
    print("TABLE 2: SAFETY GATE ROUTING & ACTION DISTRIBUTION")
    print("=" * 80)
    print(df_safety.to_string(index=False))
    print("=" * 80)

    return df_results, df_safety


def main():
    parser = argparse.ArgumentParser(description="Offline Benchmark Runner for DuckerOCR-Restore-Thai")
    parser.add_argument(
        "--data",
        type=str,
        default=str(PROJECT_ROOT / "data" / "processed" / "test_id.jsonl"),
        help="Path to evaluation dataset (JSONL)",
    )
    parser.add_argument(
        "--model_dir",
        type=str,
        default=str(PROJECT_ROOT / "models" / "byt5_thai_ocr_ct2_int8"),
        help="Path to CTranslate2 INT8 model directory",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of test samples (e.g. 50)",
    )
    parser.add_argument(
        "--batch_size",
        "--batch-size",
        type=int,
        default=16,
        help="Batch size for translation",
    )

    args = parser.parse_args()
    run_benchmark(
        dataset_path=args.data,
        model_dir=args.model_dir,
        limit=args.limit,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
