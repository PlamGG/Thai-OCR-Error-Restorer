"""
DuckerOCR Tier 3B Real-World Benchmark Evaluator across 20 Authentic Documents.
Measures:
1. Baseline Raw EasyOCR CER vs DuckerOCR Restored CER (and relative CER reduction)
2. Digit Preservation Rate (DPR >= 99.8%)
3. Overcorrection Rate (OR <= 2.0% on clean lines)
4. Domain-by-Domain breakdown (Government, Finance, Retail, Academic)
5. Mandatory 20-Case Error Analysis (10 Success Cases vs 10 Known Limitations)
"""

import os
import sys
import re
import json
import time
from pathlib import Path
from typing import Dict, List, Tuple
from difflib import SequenceMatcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

os.environ["PYTHAINLP_DATA_DIR"] = str(PROJECT_ROOT / "models" / "pythainlp_data")

import easyocr
import ctranslate2
from transformers import AutoTokenizer

from stage1_normalizer import Stage1Normalizer
from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
from risk_router import RiskProxyRouter
from semantic_guard import SemanticGuard
from eval_metrics import compute_cer, compute_dpr, compute_overcorrection_rate, levenshtein_distance

def clean_gt_line(raw_line: str) -> str:
    """Clean markdown artifacts, html tags, and pipes from ground truth."""
    # Strip HTML tags
    line = re.sub(r"<[^>]+>", " ", raw_line)
    # Strip markdown table pipes and bullets
    line = re.sub(r"^[#\*\-\s>|]+", "", line)
    line = re.sub(r"[|]+", " ", line)
    line = re.sub(r"\s+", " ", line).strip()
    return line

def main():
    print("=" * 80)
    print("DuckerOCR Tier 3B Real-World Benchmark (20 Authentic Documents)")
    print("=" * 80)

    # 1. Initialize EasyOCR
    model_dir = PROJECT_ROOT / "models" / "easyocr"
    user_net_dir = model_dir / "user_network"
    user_net_dir.mkdir(parents=True, exist_ok=True)
    
    print("[1/3] Initializing EasyOCR (GPU accelerated)...")
    reader = easyocr.Reader(
        ['th', 'en'],
        model_storage_directory=str(model_dir),
        user_network_directory=str(user_net_dir),
        gpu=True
    )
    print("      EasyOCR ready.")

    # 2. Initialize DuckerOCR components
    print("[2/3] Initializing DuckerOCR Pipeline (ByT5 INT8 + Stage 1.5 + Guards)...")
    byt5_dir = PROJECT_ROOT / "models" / "byt5_thai_ocr_ct2_int8"
    translator = ctranslate2.Translator(str(byt5_dir), device="cpu", compute_type="int8")
    tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")

    stage1 = Stage1Normalizer()
    stage1_5 = Stage1_5ConfusionNormalizer()
    router = RiskProxyRouter()
    guard = SemanticGuard(mode="balanced")
    print("      DuckerOCR ready.")

    def restore_line_pipeline(raw_text: str) -> Tuple[str, str, str, List]:
        if not raw_text.strip():
            return raw_text, "ZONE_1", "EMPTY", []

        clean_num = raw_text.replace(",", "").replace(".", "").replace("-", "").replace("/", "").strip()
        if clean_num.isdigit():
            return raw_text, "ZONE_1", "PURE_NUM_BYPASS", []

        # Stage 1: Unicode Normalization
        s1 = stage1.normalize_unicode(raw_text)

        # Stage 1.5: High-Precision Contextual Confusion Normalization
        s1_5_res = stage1_5.normalize(s1)
        s1_5_text = s1_5_res.normalized_text

        # Stage 2: Risk Assessment
        assessment = router.compute_risk_score(s1_5_text)

        if assessment.zone == "ZONE_1":
            action_tag = "STAGE1_5_CONFUSION" if s1_5_res.changes else "STAGE1_CLEAN"
            return s1_5_text, "ZONE_1", action_tag, s1_5_res.changes

        # ByT5 Neural Transduction
        tokens = tokenizer.tokenize(s1_5_text) + ["</s>"]
        trans = translator.translate_batch([tokens], max_decoding_length=512, beam_size=2)
        hyp = trans[0].hypotheses[0]
        token_ids = tokenizer.convert_tokens_to_ids(hyp)
        pred_neural = tokenizer.decode(token_ids, skip_special_tokens=True)

        # Stage 3: Semantic Guardrails
        guard_res = guard.validate(s1_5_text, pred_neural)
        return guard_res.final_text, assessment.zone, guard_res.action, s1_5_res.changes

    # 3. Load benchmark samples
    samples_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
    with open(samples_file, "r", encoding="utf-8") as f:
        docs = json.load(f)
    print(f"[3/3] Processing {len(docs)} authentic documents across 4 domains...\n")

    all_line_evals = []
    domain_evals = {"Government": [], "Finance": [], "Retail_Receipt": [], "Academic_General": []}
    zone_counts = {"ZONE_1": 0, "ZONE_2": 0, "ZONE_3": 0}
    action_counts = {}

    start_time = time.time()

    for doc_idx, doc in enumerate(docs, start=1):
        doc_id = doc["id"]
        domain = doc["domain"]
        img_rel_path = doc["image_path"]
        img_full_path = PROJECT_ROOT / img_rel_path
        
        # Parse ground truth
        gt_raw_lines = doc["ground_truth"].splitlines()
        gt_clean_lines = [clean_gt_line(l) for l in gt_raw_lines]
        gt_clean_lines = [l for l in gt_clean_lines if len(l) >= 2]

        # EasyOCR Scan
        ocr_results = reader.readtext(str(img_full_path), detail=1)
        ocr_results.sort(key=lambda x: (x[0][0][1], x[0][0][0]))

        # Line pairing with Ground Truth
        doc_pairs = []
        for bbox, ocr_text, conf in ocr_results:
            ocr_text = ocr_text.strip()
            if len(ocr_text) < 3:
                continue

            # Find closest ground truth line
            best_sim = 0.0
            best_gt = None
            for gt_text in gt_clean_lines:
                # Direct similarity
                sim = SequenceMatcher(None, ocr_text, gt_text).ratio()
                if sim > best_sim:
                    best_sim = sim
                    best_gt = gt_text
                # Also check substring match if OCR text is a fragment of a longer GT line
                elif len(ocr_text) < len(gt_text) and ocr_text in gt_text:
                    sub_sim = len(ocr_text) / len(gt_text)
                    if sub_sim > best_sim:
                        best_sim = sub_sim
                        best_gt = ocr_text  # exact match slice

            # Acceptance threshold: similarity >= 0.40 and has Thai characters
            if best_sim >= 0.40 and best_gt is not None and any("\u0E00" <= c <= "\u0E7F" for c in ocr_text):
                doc_pairs.append((ocr_text, best_gt, conf))

        print(f"[{doc_idx:02d}/20] {domain:<16} | Doc ID: {doc_id} | OCR Lines: {len(ocr_results):<3} | Matched: {len(doc_pairs):<3}")

        # Run restoration on each matched pair
        for raw_text, ref_text, conf in doc_pairs:
            restored_text, zone, action, changes = restore_line_pipeline(raw_text)
            
            raw_cer = compute_cer([raw_text], [ref_text])
            restored_cer = compute_cer([restored_text], [ref_text])
            
            zone_counts[zone] = zone_counts.get(zone, 0) + 1
            action_counts[action] = action_counts.get(action, 0) + 1

            record = {
                "doc_id": doc_id,
                "domain": domain,
                "raw_text": raw_text,
                "restored_text": restored_text,
                "ground_truth": ref_text,
                "raw_cer": raw_cer,
                "restored_cer": restored_cer,
                "cer_diff": restored_cer - raw_cer, # negative means improvement
                "zone": zone,
                "action": action,
                "changes": changes,
                "is_clean_orig": (raw_text == ref_text),
                "is_overcorrected": (raw_text == ref_text and restored_text != raw_text),
                "ocr_confidence": conf
            }
            all_line_evals.append(record)
            domain_evals[domain].append(record)

    elapsed = time.time() - start_time
    total_lines = len(all_line_evals)
    print(f"\nCompleted evaluation of {total_lines} lines across 20 documents in {elapsed:.2f}s ({elapsed/total_lines*1000:.1f}ms/line).\n")

    # Metrics Computation
    raw_preds = [r["raw_text"] for r in all_line_evals]
    restored_preds = [r["restored_text"] for r in all_line_evals]
    gt_refs = [r["ground_truth"] for r in all_line_evals]

    overall_raw_cer = compute_cer(raw_preds, gt_refs)
    overall_restored_cer = compute_cer(restored_preds, gt_refs)
    rel_reduction = ((overall_raw_cer - overall_restored_cer) / overall_raw_cer * 100) if overall_raw_cer > 0 else 0.0

    overall_dpr = compute_dpr(restored_preds, gt_refs)
    clean_lines_orig = [r["raw_text"] for r in all_line_evals if r["is_clean_orig"]]
    clean_lines_restored = [r["restored_text"] for r in all_line_evals if r["is_clean_orig"]]
    overall_or = compute_overcorrection_rate(clean_lines_restored, clean_lines_orig)

    # Print Summary Table
    print("=" * 80)
    print("TIER 3B BENCHMARK METRIC SUMMARY (20 AUTHENTIC REAL DOCUMENTS)")
    print("=" * 80)
    print(f"Total Evaluated Lines:           {total_lines}")
    print(f"Total Perfectly Clean Lines:     {len(clean_lines_orig)}")
    print(f"Baseline EasyOCR Raw CER:        {overall_raw_cer * 100:.2f}%")
    print(f"DuckerOCR Restored CER:          {overall_restored_cer * 100:.2f}%")
    print(f"Relative CER Reduction:          {rel_reduction:.2f}% (Target: 40% - 55%)")
    print(f"Digit Preservation Rate (DPR):   {overall_dpr * 100:.2f}% (Target: >= 99.8%)")
    print(f"Overcorrection Rate (OR):        {overall_or * 100:.2f}% (Target: <= 2.0%)")
    print("-" * 80)

    # Domain Breakdown Table
    print(f"{'Domain':<18} | {'Lines':<6} | {'Raw CER':<9} | {'Restored CER':<13} | {'CER Reduc %':<12} | {'DPR %':<7}")
    print("-" * 80)
    domain_summary = {}
    for d, recs in domain_evals.items():
        if not recs:
            continue
        d_raw = [r["raw_text"] for r in recs]
        d_res = [r["restored_text"] for r in recs]
        d_gt = [r["ground_truth"] for r in recs]
        d_raw_cer = compute_cer(d_raw, d_gt)
        d_res_cer = compute_cer(d_res, d_gt)
        d_red = ((d_raw_cer - d_res_cer) / d_raw_cer * 100) if d_raw_cer > 0 else 0.0
        d_dpr = compute_dpr(d_res, d_gt)
        domain_summary[d] = {
            "lines": len(recs),
            "raw_cer": d_raw_cer,
            "restored_cer": d_res_cer,
            "cer_reduction_pct": d_red,
            "dpr": d_dpr
        }
        print(f"{d:<18} | {len(recs):<6} | {d_raw_cer*100:6.2f}%  | {d_res_cer*100:6.2f}%       | {d_red:8.2f}%   | {d_dpr*100:5.2f}%")
    print("-" * 80)

    # Pipeline Routing & Guard Breakdown
    print("\n[Pipeline Component Distribution]")
    print(f"Risk Zones:  Zone 1 (Bypass/Clean): {zone_counts.get('ZONE_1', 0)} ({zone_counts.get('ZONE_1', 0)/total_lines*100:.1f}%) | "
          f"Zone 2 (Targeted): {zone_counts.get('ZONE_2', 0)} ({zone_counts.get('ZONE_2', 0)/total_lines*100:.1f}%) | "
          f"Zone 3 (Heavy): {zone_counts.get('ZONE_3', 0)} ({zone_counts.get('ZONE_3', 0)/total_lines*100:.1f}%)")
    print(f"Action Tags: {action_counts}")

    # Mandatory 20-Case Error Analysis:
    # 10 Success Cases (Restored CER < Raw CER)
    success_candidates = [r for r in all_line_evals if r["cer_diff"] < 0]
    # Sort by improvement magnitude
    success_candidates.sort(key=lambda x: x["cer_diff"])
    top_10_success = success_candidates[:10]

    # 10 Known Limitations / Edge Cases
    # Candidates: ByT5 rejected/reverted by Guard, or difficult segmentation / OOD
    reverted_or_hard = [r for r in all_line_evals if "REVERT" in r["action"] or (r["cer_diff"] >= 0 and r["raw_cer"] > 0)]
    reverted_or_hard.sort(key=lambda x: x["raw_cer"], reverse=True)
    top_10_limitations = reverted_or_hard[:10]

    # Save to JSON
    report_data = {
        "metadata": {
            "total_documents": len(docs),
            "total_evaluated_lines": total_lines,
            "clean_lines_count": len(clean_lines_orig),
            "runtime_seconds": elapsed,
            "overall_metrics": {
                "raw_cer_pct": round(overall_raw_cer * 100, 2),
                "restored_cer_pct": round(overall_restored_cer * 100, 2),
                "relative_cer_reduction_pct": round(rel_reduction, 2),
                "dpr_pct": round(overall_dpr * 100, 2),
                "overcorrection_rate_pct": round(overall_or * 100, 2)
            },
            "domain_breakdown": domain_summary,
            "zone_distribution": zone_counts,
            "action_distribution": action_counts
        },
        "error_analysis": {
            "success_cases": top_10_success,
            "known_limitations": top_10_limitations
        },
        "all_lines": all_line_evals
    }

    out_json = PROJECT_ROOT / "docs" / "real_benchmark_20" / "tier3b_benchmark_results.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)
    print(f"\nFull benchmark results saved to {out_json}")

if __name__ == "__main__":
    main()
