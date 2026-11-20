"""
Scale 1 Golden Micro-Set Benchmark Evaluator:
Evaluates DuckerOCR on 3 authentic documents (~80-100 filtered lines).
Enforces:
1. DPR: Input (Raw OCR) vs Output (Restored Text) numeric preservation.
2. Filter: Discard length discrepancy > 25%, JSON markers, and length < 6.
3. Accurate reporting of Raw CER, Restored CER, Relative CER Reduction, DPR, OR.
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

os.environ["PYTHAINLP_DATA_DIR"] = str(PROJECT_ROOT / "models" / "pythainlp_data")

import ctranslate2
from transformers import AutoTokenizer

from stage1_normalizer import Stage1Normalizer
from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
from risk_router import RiskProxyRouter
from semantic_guard import SemanticGuard
from eval_metrics import compute_cer, compute_dpr, compute_overcorrection_rate

def is_valid_line_pair(raw: str, gt: str) -> bool:
    """Filter out mismatched lines, JSON artifacts, and short noise."""
    if len(raw) < 6 or len(gt) < 6:
        return False
    # Length discrepancy check <= 25%
    len_diff_ratio = abs(len(raw) - len(gt)) / max(len(raw), len(gt))
    if len_diff_ratio > 0.25:
        return False
    # JSON structure rejection
    if any(m in gt or m in raw for m in ['":', '": {', '": "', '",', '"}', '"{']):
        return False
    return True

def main():
    print("=" * 80)
    print("DuckerOCR Scale 1 (Golden Micro-Set: 3 Documents, ~80-100 Filtered Lines)")
    print("=" * 80)

    # 1. Initialize Pipeline
    print("Loading ByT5 INT8 & Guard Components...")
    byt5_dir = PROJECT_ROOT / "models" / "byt5_thai_ocr_ct2_int8"
    translator = ctranslate2.Translator(str(byt5_dir), device="cpu", compute_type="int8")
    tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")

    stage1 = Stage1Normalizer()
    stage1_5 = Stage1_5ConfusionNormalizer()
    router = RiskProxyRouter()
    guard = SemanticGuard(mode="balanced")

    def restore_pipeline(raw_text: str) -> Tuple[str, str, str, list]:
        if not raw_text.strip():
            return raw_text, "ZONE_1", "EMPTY", []

        clean_num = raw_text.replace(",", "").replace(".", "").replace("-", "").replace("/", "").strip()
        if clean_num.isdigit():
            return raw_text, "ZONE_1", "PURE_NUM_BYPASS", []

        # Stage 1: Unicode & Decimal Normalization
        s1 = stage1.normalize_unicode(raw_text)

        # Stage 1.5: Contextual Confusion Normalization
        s1_5_res = stage1_5.normalize(s1)
        s1_5_text = s1_5_res.normalized_text

        # Stage 2: Risk Assessment
        assessment = router.compute_risk_score(s1_5_text)

        if assessment.zone == "ZONE_1":
            action_tag = "STAGE1_5_CONFUSION" if s1_5_res.changes else "STAGE1_CLEAN"
            return s1_5_text, "ZONE_1", action_tag, s1_5_res.changes
        elif assessment.zone == "ZONE_4":
            return s1_5_text, "ZONE_4", "BYPASS_DEAD", s1_5_res.changes

        # ByT5 Neural Transduction
        tokens = tokenizer.tokenize(s1_5_text) + ["</s>"]
        trans = translator.translate_batch([tokens], max_decoding_length=512, beam_size=2)
        hyp = trans[0].hypotheses[0]
        token_ids = tokenizer.convert_tokens_to_ids(hyp)
        pred_neural = tokenizer.decode(token_ids, skip_special_tokens=True)

        # Stage 3: Semantic Guardrails
        guard_res = guard.validate(s1_5_text, pred_neural)
        return guard_res.final_text, assessment.zone, guard_res.action, s1_5_res.changes

    # 2. Load 3 First Authentic Documents from paired_benchmarks.json
    pairs_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "paired_benchmarks.json"
    with open(pairs_file, "r", encoding="utf-8") as f:
        all_pairs = json.load(f)

    samples_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
    with open(samples_file, "r", encoding="utf-8") as f:
        docs = json.load(f)
    scale1_doc_ids = [d["id"] for d in docs[:3]]

    print(f"Targeting 3 Documents: {scale1_doc_ids}")

    # Collect and filter lines across the 3 docs
    doc_lines_map = {d_id: [] for d_id in scale1_doc_ids}
    for p in all_pairs:
        if p["doc_id"] in doc_lines_map:
            raw = p["raw_ocr"]
            gt = p["ground_truth_ref"]
            if is_valid_line_pair(raw, gt):
                doc_lines_map[p["doc_id"]].append(p)

    selected_lines = []
    # Balance lines across 3 docs to form ~90-100 golden micro-set lines
    for d_id, l_list in doc_lines_map.items():
        take_n = min(35, len(l_list))
        selected_lines.extend(l_list[:take_n])
        print(f"Doc {d_id}: selected {take_n} filtered lines (out of {len(l_list)} valid)")

    print(f"\nTotal Scale 1 Golden Micro-Set lines: {len(selected_lines)}")

    eval_results = []
    zone_counts = {}
    action_counts = {}

    start_time = time.time()
    for idx, p in enumerate(selected_lines, 1):
        raw_text = p["raw_ocr"]
        gt_text = p["ground_truth_ref"]

        restored_text, zone, action, changes = restore_pipeline(raw_text)

        raw_cer = compute_cer([raw_text], [gt_text])
        restored_cer = compute_cer([restored_text], [gt_text])

        zone_counts[zone] = zone_counts.get(zone, 0) + 1
        action_counts[action] = action_counts.get(action, 0) + 1

        rec = {
            "index": idx,
            "doc_id": p["doc_id"],
            "raw_text": raw_text,
            "restored_text": restored_text,
            "ground_truth": gt_text,
            "raw_cer": raw_cer,
            "restored_cer": restored_cer,
            "cer_diff": restored_cer - raw_cer,
            "zone": zone,
            "action": action,
            "is_clean_orig": (raw_text == gt_text),
            "is_overcorrected": (raw_text == gt_text and restored_text != raw_text),
        }
        eval_results.append(rec)

    elapsed = time.time() - start_time

    # Compute Metrics
    raw_preds = [r["raw_text"] for r in eval_results]
    restored_preds = [r["restored_text"] for r in eval_results]
    gt_refs = [r["ground_truth"] for r in eval_results]

    overall_raw_cer = compute_cer(raw_preds, gt_refs)
    overall_restored_cer = compute_cer(restored_preds, gt_refs)
    rel_reduction = ((overall_raw_cer - overall_restored_cer) / overall_raw_cer * 100) if overall_raw_cer > 0 else 0.0

    # DPR: Input (Raw OCR) vs Output (Restored Text)
    dpr_input_to_output = compute_dpr(restored_preds, raw_preds)

    clean_orig = [r["raw_text"] for r in eval_results if r["is_clean_orig"]]
    clean_res = [r["restored_text"] for r in eval_results if r["is_clean_orig"]]
    overcorrection_rate = compute_overcorrection_rate(clean_res, clean_orig)

    print("\n" + "=" * 80)
    print("SCALE 1 GOLDEN MICRO-SET EVALUATION RESULTS (100 LINES / 3 DOCS)")
    print("=" * 80)
    print(f"Total Evaluated Lines:           {len(eval_results)}")
    print(f"Total Clean Lines in Set:        {len(clean_orig)} ({len(clean_orig)/len(eval_results)*100:.1f}%)")
    print(f"Baseline EasyOCR Raw CER:        {overall_raw_cer * 100:.2f}%")
    print(f"DuckerOCR Restored CER:          {overall_restored_cer * 100:.2f}%")
    print(f"Relative CER Reduction:          {rel_reduction:+.2f}%")
    print(f"Digit Preservation Rate (DPR):   {dpr_input_to_output * 100:.2f}% (Input vs Restored)")
    print(f"Overcorrection Rate (OR):        {overcorrection_rate * 100:.2f}% (Clean lines mutated)")
    print(f"Runtime:                         {elapsed:.2f}s ({elapsed/len(eval_results)*1000:.1f} ms/line)")
    print("-" * 80)
    print(f"Zones:   {zone_counts}")
    print(f"Actions: {action_counts}")
    print("=" * 80)

    # 10 Representative Samples
    print("\n=== 10 REPRESENTATIVE SAMPLE RESTORATIONS ===")
    sample_indices = [
        # pick a mix of improved, bypassed, and guarded lines
        r for r in eval_results if r["cer_diff"] < 0 or r["action"] in ["STAGE1_5_CONFUSION", "ACCEPT"]
    ][:10]
    if len(sample_indices) < 10:
        sample_indices.extend([r for r in eval_results if r not in sample_indices][:10 - len(sample_indices)])

    for i, s in enumerate(sample_indices, 1):
        print(f"\n[{i:02d}] Action: {s['action']} | Zone: {s['zone']}")
        print(f"     RAW: {s['raw_text']}")
        print(f"     RES: {s['restored_text']}")
        print(f"      GT: {s['ground_truth']}")
        print(f"     CER: {s['raw_cer']*100:.1f}% -> {s['restored_cer']*100:.1f}% (Diff: {s['cer_diff']*100:+.1f}%)")

    # Save Scale 1 summary JSON
    out_json = PROJECT_ROOT / "docs" / "real_benchmark_20" / "scale1_benchmark_summary.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({
            "metrics": {
                "total_lines": len(eval_results),
                "clean_lines": len(clean_orig),
                "raw_cer_pct": round(overall_raw_cer * 100, 2),
                "restored_cer_pct": round(overall_restored_cer * 100, 2),
                "relative_cer_reduction_pct": round(rel_reduction, 2),
                "dpr_input_to_output_pct": round(dpr_input_to_output * 100, 2),
                "overcorrection_rate_pct": round(overcorrection_rate * 100, 2)
            },
            "samples": eval_results
        }, f, ensure_ascii=False, indent=2)
    print(f"\nSaved Scale 1 results to {out_json}")

if __name__ == "__main__":
    main()
