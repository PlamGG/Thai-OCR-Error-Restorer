"""
Scale 2 Benchmark Evaluator (Controlled Blind Test):
Evaluates DuckerOCR on 6 authentic documents (~200-220 filtered lines).
Strict Constraints:
1. Frozen Pipeline: Zero modifications to Stage 1, Stage 1.5, Router, or Guard.
2. Reports:
   - Part A: Blind Test on 3 NEW Unseen Docs (Docs 4, 5, 6)
   - Part B: Consolidated Scale 2 (All 6 Docs)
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
    print("DuckerOCR Scale 2 (Blind Test: 6 Documents, ~200 Filtered Lines)")
    print("=" * 80)

    # 1. Initialize Pipeline
    print("Loading Frozen Pipeline Components...")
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

    # 2. Load Real Benchmark Ground Truth & Raw Pairs
    aligned_pairs_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "paired_benchmarks.json"
    with open(aligned_pairs_file, "r", encoding="utf-8") as f:
        all_pairs = json.load(f)

    samples_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
    with open(samples_file, "r", encoding="utf-8") as f:
        docs = json.load(f)

    scale2_doc_ids = [d["id"] for d in docs[:6]]
    seen_doc_ids = scale2_doc_ids[:3]
    unseen_doc_ids = scale2_doc_ids[3:6]

    print(f"Targeting 6 Documents: {scale2_doc_ids}")
    print(f"  Seen Docs (Scale 1):   {seen_doc_ids}")
    print(f"  Unseen Docs (Blind):   {unseen_doc_ids}")

    # Collect and filter lines across the 6 docs
    doc_lines_map = {d_id: [] for d_id in scale2_doc_ids}
    for p in all_pairs:
        if p["doc_id"] in doc_lines_map:
            raw = p["raw_ocr"]
            gt = p["ground_truth_ref"]
            if is_valid_line_pair(raw, gt):
                doc_lines_map[p["doc_id"]].append(p)

    selected_lines = []
    for d_id, l_list in doc_lines_map.items():
        take_n = min(35, len(l_list))
        selected_lines.extend(l_list[:take_n])
        print(f"Doc {d_id}: selected {take_n} filtered lines (out of {len(l_list)} valid)")

    print(f"\nTotal Scale 2 lines: {len(selected_lines)}")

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
            "is_unseen": (p["doc_id"] in unseen_doc_ids),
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

    # Function to compute metrics for a subset
    def summarize(subset: List[dict], label: str):
        r_preds = [r["raw_text"] for r in subset]
        res_preds = [r["restored_text"] for r in subset]
        gt_refs = [r["ground_truth"] for r in subset]

        o_raw_cer = compute_cer(r_preds, gt_refs)
        o_res_cer = compute_cer(res_preds, gt_refs)
        rel_red = ((o_raw_cer - o_res_cer) / o_raw_cer * 100) if o_raw_cer > 0 else 0.0
        dpr = compute_dpr(res_preds, r_preds)

        clean_o = [r["raw_text"] for r in subset if r["is_clean_orig"]]
        clean_r = [r["restored_text"] for r in subset if r["is_clean_orig"]]
        orc = compute_overcorrection_rate(clean_r, clean_o)

        print("\n" + "=" * 70)
        print(f"METRICS: {label} ({len(subset)} lines)")
        print("=" * 70)
        print(f"Baseline EasyOCR Raw CER:        {o_raw_cer * 100:.2f}%")
        print(f"DuckerOCR Restored CER:          {o_res_cer * 100:.2f}%")
        print(f"Relative CER Reduction:          {rel_red:+.2f}%")
        print(f"Digit Preservation Rate (DPR):   {dpr * 100:.2f}% (Input vs Restored)")
        print(f"Overcorrection Rate (OR):        {orc * 100:.2f}% (Clean lines: {len(clean_o)})")
        print("-" * 70)
        return {
            "total_lines": len(subset),
            "clean_lines": len(clean_o),
            "raw_cer_pct": round(o_raw_cer * 100, 2),
            "restored_cer_pct": round(o_res_cer * 100, 2),
            "relative_cer_reduction_pct": round(rel_red, 2),
            "dpr_pct": round(dpr * 100, 2),
            "overcorrection_rate_pct": round(orc * 100, 2),
        }

    unseen_subset = [r for r in eval_results if r["is_unseen"]]
    unseen_summary = summarize(unseen_subset, "PART A: BLIND TEST ON 3 UNSEEN DOCS (Docs 4, 5, 6)")
    total_summary = summarize(eval_results, "PART B: CONSOLIDATED SCALE 2 (All 6 Docs)")

    print(f"\nRuntime: {elapsed:.2f}s ({elapsed/len(eval_results)*1000:.1f} ms/line)")
    print(f"Zones:   {zone_counts}")
    print(f"Actions: {action_counts}")

    # Save summary
    out_json = PROJECT_ROOT / "docs" / "real_benchmark_20" / "scale2_benchmark_summary.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({
            "metrics_unseen_blind": unseen_summary,
            "metrics_consolidated": total_summary,
            "samples": eval_results,
        }, f, ensure_ascii=False, indent=2)

    print(f"\nSaved Scale 2 results to {out_json}")

if __name__ == "__main__":
    main()
