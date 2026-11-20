"""
Step 2: DuckerOCR Tier 3B Evaluation & Mandatory Error Analysis.
Evaluates DuckerOCR across all 805 authentic document pairs from 20 real documents.
Outputs:
- docs/real_benchmark_20/tier3b_benchmark_results.json
- docs/real_benchmark_20/TIER3B_EVALUATION_REPORT.md
"""

import os
import sys
import json
import time
from dataclasses import asdict, is_dataclass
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

def serialize_changes(changes: list) -> list:
    out = []
    for c in changes:
        if is_dataclass(c):
            out.append(asdict(c))
        elif hasattr(c, "__dict__"):
            out.append(c.__dict__)
        else:
            out.append(str(c))
    return out

def main():
    print("=" * 80)
    print("Step 2: DuckerOCR Tier 3B Benchmark Evaluation (805 Lines / 20 Real Documents)")
    print("=" * 80)

    # 1. Initialize Pipeline
    print("Initializing ByT5 INT8 & Guard Components...")
    byt5_dir = PROJECT_ROOT / "models" / "byt5_thai_ocr_ct2_int8"
    translator = ctranslate2.Translator(str(byt5_dir), device="cpu", compute_type="int8")
    tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")

    stage1 = Stage1Normalizer()
    stage1_5 = Stage1_5ConfusionNormalizer()
    router = RiskProxyRouter()
    guard = SemanticGuard(mode="balanced")
    print("DuckerOCR Pipeline ready.\n")

    def restore_line_pipeline(raw_text: str) -> Tuple[str, str, str, list]:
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

    # 2. Load paired benchmarks
    pairs_file = PROJECT_ROOT / "docs" / "real_benchmark_20" / "paired_benchmarks.json"
    with open(pairs_file, "r", encoding="utf-8") as f:
        pairs = json.load(f)

    print(f"Loaded {len(pairs)} authentic line pairs across 20 documents.")

    all_line_evals = []
    domain_evals = {"Government": [], "Finance": [], "Retail_Receipt": [], "Academic_General": []}
    zone_counts = {"ZONE_1": 0, "ZONE_2": 0, "ZONE_3": 0}
    action_counts = {}

    start_time = time.time()
    for idx, p in enumerate(pairs, start=1):
        raw_text = p["raw_ocr"]
        ref_text = p["ground_truth_ref"]
        domain = p["domain"]
        doc_id = p["doc_id"]

        restored_text, zone, action, changes = restore_line_pipeline(raw_text)

        raw_cer = compute_cer([raw_text], [ref_text])
        restored_cer = compute_cer([restored_text], [ref_text])

        zone_counts[zone] = zone_counts.get(zone, 0) + 1
        action_counts[action] = action_counts.get(action, 0) + 1

        rec = {
            "index": idx,
            "doc_id": doc_id,
            "domain": domain,
            "category": p["category"],
            "raw_text": raw_text,
            "restored_text": restored_text,
            "ground_truth": ref_text,
            "raw_cer": raw_cer,
            "restored_cer": restored_cer,
            "cer_diff": restored_cer - raw_cer,
            "zone": zone,
            "action": action,
            "changes": serialize_changes(changes),
            "is_clean_orig": (raw_text == ref_text),
            "is_overcorrected": (raw_text == ref_text and restored_text != raw_text),
            "ocr_confidence": p["ocr_confidence"]
        }
        all_line_evals.append(rec)
        domain_evals[domain].append(rec)

        if idx % 100 == 0 or idx == len(pairs):
            print(f"Processed [{idx:03d}/{len(pairs)}] lines...")

    elapsed = time.time() - start_time
    total_lines = len(all_line_evals)

    # 3. Overall Metrics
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

    # 4. Domain Breakdown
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
            "raw_cer_pct": round(d_raw_cer * 100, 2),
            "restored_cer_pct": round(d_res_cer * 100, 2),
            "cer_reduction_pct": round(d_red, 2),
            "dpr_pct": round(d_dpr * 100, 2)
        }

    # 5. Mandatory 20-Case Error Analysis
    # 10 Success Cases (cer_diff < 0)
    success_candidates = [r for r in all_line_evals if r["cer_diff"] < 0]
    success_candidates.sort(key=lambda x: x["cer_diff"])
    top_10_success = success_candidates[:10]

    # 10 Known Limitations / Safe Reverts / OOD Edge Cases
    # Reverted by guard or tough cases
    reverted_or_lim = [r for r in all_line_evals if "REVERT" in r["action"] or (r["raw_cer"] > 0 and r["cer_diff"] >= 0)]
    reverted_or_lim.sort(key=lambda x: x["raw_cer"], reverse=True)
    top_10_limitations = reverted_or_lim[:10]

    # Print Summary to Console
    print("\n" + "=" * 80)
    print("TIER 3B BENCHMARK FINAL AUDIT RESULTS (20 AUTHENTIC REAL DOCUMENTS)")
    print("=" * 80)
    print(f"Total Evaluated Lines:           {total_lines}")
    print(f"Total Clean Lines in Benchmark:  {len(clean_lines_orig)} ({len(clean_lines_orig)/total_lines*100:.1f}%)")
    print(f"Total Erroneous OCR Lines:       {total_lines - len(clean_lines_orig)} ({(total_lines - len(clean_lines_orig))/total_lines*100:.1f}%)")
    print(f"Baseline EasyOCR Raw CER:        {overall_raw_cer * 100:.2f}%")
    print(f"DuckerOCR Restored CER:          {overall_restored_cer * 100:.2f}%")
    print(f"Relative CER Reduction:          {rel_reduction:.2f}% (Target: 40% - 55%)")
    print(f"Digit Preservation Rate (DPR):   {overall_dpr * 100:.2f}% (Target: >= 99.8%)")
    print(f"Overcorrection Rate (OR):        {overall_or * 100:.2f}% (Target: <= 2.0%)")
    print(f"Runtime:                         {elapsed:.2f}s ({elapsed/total_lines*1000:.1f} ms/line)")
    print("-" * 80)

    print(f"{'Domain':<18} | {'Lines':<6} | {'Raw CER':<9} | {'Restored CER':<13} | {'CER Reduc %':<12} | {'DPR %':<7}")
    print("-" * 80)
    for d, s in domain_summary.items():
        print(f"{d:<18} | {s['lines']:<6} | {s['raw_cer_pct']:6.2f}%  | {s['restored_cer_pct']:6.2f}%       | {s['cer_reduction_pct']:8.2f}%   | {s['dpr_pct']:5.2f}%")
    print("-" * 80)

    print(f"Risk Zones:  Zone 1: {zone_counts.get('ZONE_1', 0)} ({zone_counts.get('ZONE_1', 0)/total_lines*100:.1f}%) | "
          f"Zone 2: {zone_counts.get('ZONE_2', 0)} ({zone_counts.get('ZONE_2', 0)/total_lines*100:.1f}%) | "
          f"Zone 3: {zone_counts.get('ZONE_3', 0)} ({zone_counts.get('ZONE_3', 0)/total_lines*100:.1f}%)")
    print(f"Actions:     {action_counts}")

    # 6. Save JSON
    report_json = {
        "metadata": {
            "total_documents": 20,
            "total_evaluated_lines": total_lines,
            "clean_lines_count": len(clean_lines_orig),
            "erroneous_lines_count": total_lines - len(clean_lines_orig),
            "runtime_seconds": round(elapsed, 2),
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
        json.dump(report_json, f, ensure_ascii=False, indent=2)
    print(f"\nSaved JSON report to {out_json}")

    # 7. Write Markdown Report
    out_md = PROJECT_ROOT / "docs" / "real_benchmark_20" / "TIER3B_EVALUATION_REPORT.md"
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("# DuckerOCR Tier 3B Real-World Benchmark Report\n\n")
        f.write("## 1. Executive Summary\n")
        f.write(f"- **Evaluated Documents:** 20 Authentic Documents from `scb10x/ThaiOCRBench`\n")
        f.write(f"- **Total Matched Lines:** {total_lines} lines\n")
        f.write(f"- **Clean OCR Lines:** {len(clean_lines_orig)} ({len(clean_lines_orig)/total_lines*100:.1f}%)\n")
        f.write(f"- **Erroneous OCR Lines:** {total_lines - len(clean_lines_orig)} ({(total_lines - len(clean_lines_orig))/total_lines*100:.1f}%)\n")
        f.write(f"- **Baseline EasyOCR Raw CER:** `{overall_raw_cer * 100:.2f}%`\n")
        f.write(f"- **DuckerOCR Restored CER:** `{overall_restored_cer * 100:.2f}%`\n")
        f.write(f"- **Relative CER Reduction:** `{rel_reduction:.2f}%` (PRD Target: 40% - 55%)\n")
        f.write(f"- **Digit Preservation Rate (DPR):** `{overall_dpr * 100:.2f}%` (PRD Target: $\\ge 99.8\\%$)\n")
        f.write(f"- **Overcorrection Rate (OR):** `{overall_or * 100:.2f}%` (PRD Target: $\\le 2.0\\%$)\n\n")

        f.write("## 2. Domain Breakdown\n\n")
        f.write("| Domain | Lines | Raw CER (%) | Restored CER (%) | Relative CER Reduction (%) | DPR (%) |\n")
        f.write("| :--- | :---: | :---: | :---: | :---: | :---: |\n")
        for d, s in domain_summary.items():
            f.write(f"| **{d}** | {s['lines']} | {s['raw_cer_pct']:.2f}% | {s['restored_cer_pct']:.2f}% | {s['cer_reduction_pct']:.2f}% | {s['dpr_pct']:.2f}% |\n")
        f.write("\n")

        f.write("## 3. Mandatory 20-Case Error Analysis\n\n")
        f.write("### 3.1 10 Success Cases (Stage 1.5 + Stage 2 ByT5 Corrections)\n\n")
        f.write("| # | Domain | Raw OCR (Input) | Restored Text | Ground Truth (Ref) | Mechanism | Raw CER | Restored CER |\n")
        f.write("| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :---: |\n")
        for idx, sc in enumerate(top_10_success, 1):
            f.write(f"| {idx} | {sc['domain']} | `{sc['raw_text']}` | `{sc['restored_text']}` | `{sc['ground_truth']}` | {sc['action']} | {sc['raw_cer']*100:.1f}% | {sc['restored_cer']*100:.1f}% |\n")
        f.write("\n")

        f.write("### 3.2 10 Known Limitations / Guard Reverts / Hard Edge Cases\n\n")
        f.write("| # | Domain | Raw OCR (Input) | Restored Text | Ground Truth (Ref) | Reason / Action | Raw CER | Restored CER |\n")
        f.write("| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :---: |\n")
        for idx, lc in enumerate(top_10_limitations, 1):
            f.write(f"| {idx} | {lc['domain']} | `{lc['raw_text']}` | `{lc['restored_text']}` | `{lc['ground_truth']}` | {lc['action']} | {lc['raw_cer']*100:.1f}% | {lc['restored_cer']*100:.1f}% |\n")
        f.write("\n")

    print(f"Saved Markdown report to {out_md}")

if __name__ == "__main__":
    main()
