"""
Scale 3 Final Benchmark Evaluator (Full 20 Authentic Documents):
Evaluates DuckerOCR on all 20 authentic documents spanning Government, Finance, Legal, and Utilities.
Uses Frozen Config 1 (Current Baseline):
- Stage 1 Unicode Canonical & Pre-masking Normalizer
- Stage 1.5 Contextual Confusion Normalizer
- Risk Proxy Router
- Semantic Guard (mode='balanced')
- Updated DPR with Alphanumeric Decimal Fix Recognition
- Clean Line Filter (reject length < 6, length discrepancy > 25%, and JSON markers)
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Dict, List, Tuple
from collections import defaultdict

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
    print("=" * 85)
    print("DuckerOCR Scale 3: Final Benchmark Evaluation (Full 20 Authentic Documents)")
    print("=" * 85)

    # 1. Initialize Pipeline (Frozen Config 1)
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

    # 2. Load Ground Truth & Paired Benchmarks
    samples_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "benchmark_samples.json"
    with open(samples_file, "r", encoding="utf-8") as f:
        docs = json.load(f)

    doc_meta = {d["id"]: d for d in docs}
    all_doc_ids = [d["id"] for d in docs]
    print(f"Total target documents: {len(all_doc_ids)}")

    aligned_pairs_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "paired_benchmarks.json"
    with open(aligned_pairs_file, "r", encoding="utf-8") as f:
        all_pairs = json.load(f)

    doc_lines_map = defaultdict(list)
    for p in all_pairs:
        d_id = p["doc_id"]
        if d_id in doc_meta:
            raw = p["raw_ocr"]
            gt = p["ground_truth_ref"]
            if is_valid_line_pair(raw, gt):
                doc_lines_map[d_id].append(p)

    selected_lines = []
    print("\nLine distribution per document (filtered):")
    for d_id in all_doc_ids:
        l_list = doc_lines_map[d_id]
        take_n = min(35, len(l_list))
        selected_lines.extend(l_list[:take_n])
        d_domain = doc_meta[d_id].get("domain", "Unknown")
        print(f"  Doc {d_id} [{d_domain:<11}]: selected {take_n:>2} lines (valid: {len(l_list):>2})")

    print(f"\nTotal Scale 3 lines selected across 20 documents: {len(selected_lines)}")

    eval_results = []
    zone_counts = defaultdict(int)
    action_counts = defaultdict(int)

    start_time = time.time()
    for idx, p in enumerate(selected_lines, 1):
        raw_text = p["raw_ocr"]
        gt_text = p["ground_truth_ref"]
        d_id = p["doc_id"]
        domain = doc_meta[d_id].get("domain", "Unknown")

        restored_text, zone, action, changes = restore_pipeline(raw_text)

        raw_cer = compute_cer([raw_text], [gt_text])
        restored_cer = compute_cer([restored_text], [gt_text])

        zone_counts[zone] += 1
        action_counts[action] += 1

        rec = {
            "index": idx,
            "doc_id": d_id,
            "domain": domain,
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

        if idx % 50 == 0 or idx == len(selected_lines):
            cur_el = time.time() - start_time
            print(f"  Processed {idx}/{len(selected_lines)} lines ({cur_el:.1f}s, {cur_el/idx*1000:.1f} ms/line)...")

    total_time = time.time() - start_time

    # Function to compute metrics for a subset
    def summarize(subset: List[dict]):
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

        regressed = sum(1 for r in subset if r["cer_diff"] > 0)
        improved = sum(1 for r in subset if r["cer_diff"] < 0)

        return {
            "total_lines": len(subset),
            "clean_lines": len(clean_o),
            "raw_cer_pct": round(o_raw_cer * 100, 2),
            "restored_cer_pct": round(o_res_cer * 100, 2),
            "relative_cer_reduction_pct": round(rel_red, 2),
            "dpr_pct": round(dpr * 100, 2),
            "overcorrection_rate_pct": round(orc * 100, 2),
            "lines_improved": improved,
            "lines_regressed": regressed,
        }

    overall_metrics = summarize(eval_results)

    # Domain breakdown
    domain_map = defaultdict(list)
    for r in eval_results:
        domain_map[r["domain"]].append(r)

    domain_metrics = {}
    for dom, dom_list in sorted(domain_map.items()):
        domain_metrics[dom] = summarize(dom_list)

    print("\n" + "=" * 85)
    print("SCALE 3 FINAL BENCHMARK RESULTS (20 AUTHENTIC DOCUMENTS)")
    print("=" * 85)
    print(f"Total Evaluated Lines:           {overall_metrics['total_lines']}")
    print(f"Clean Lines in Benchmark:        {overall_metrics['clean_lines']} ({overall_metrics['clean_lines']/overall_metrics['total_lines']*100:.1f}%)")
    print(f"Baseline EasyOCR Raw CER:        {overall_metrics['raw_cer_pct']:.2f}%")
    print(f"DuckerOCR Restored CER:          {overall_metrics['restored_cer_pct']:.2f}%")
    print(f"Relative CER Reduction:          {overall_metrics['relative_cer_reduction_pct']:+.2f}%")
    print(f"Digit Preservation Rate (DPR):   {overall_metrics['dpr_pct']:.2f}%")
    print(f"Overcorrection Rate (OR):        {overall_metrics['overcorrection_rate_pct']:.2f}%")
    print(f"Lines Improved:                  {overall_metrics['lines_improved']}")
    print(f"Lines Regressed:                 {overall_metrics['lines_regressed']}")
    print(f"Total Runtime:                   {total_time:.2f}s ({total_time/len(eval_results)*1000:.1f} ms/line)")
    print("-" * 85)
    print(f"Zones:   {dict(zone_counts)}")
    print(f"Actions: {dict(action_counts)}")
    print("=" * 85)

    print("\n=== DOMAIN BREAKDOWN ===")
    print(f"{'Domain':<16} | {'Lines':<6} | {'Raw CER':<9} | {'Res CER':<9} | {'Rel Red':<10} | {'DPR':<8} | {'OR':<6}")
    print("-" * 85)
    for dom, m in domain_metrics.items():
        print(f"{dom:<16} | {m['total_lines']:<6} | {m['raw_cer_pct']:>6.2f}%  | {m['restored_cer_pct']:>6.2f}%  | {m['relative_cer_reduction_pct']:>+8.2f}% | {m['dpr_pct']:>6.2f}% | {m['overcorrection_rate_pct']:>5.2f}%")
    print("=" * 85)

    # Save summary JSON
    out_json = PROJECT_ROOT / "docs" / "real_benchmark_20" / "scale3_final_benchmark_summary.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({
            "overall_metrics": overall_metrics,
            "domain_metrics": domain_metrics,
            "zones": dict(zone_counts),
            "actions": dict(action_counts),
            "runtime_sec": round(total_time, 2),
            "samples": eval_results,
        }, f, ensure_ascii=False, indent=2)

    print(f"\nFinal Scale 3 results saved to {out_json}")

if __name__ == "__main__":
    main()
