"""
DuckerOCR-Restore-Thai: CLI and Unified Pipeline Interface
=========================================================
Run directly from terminal to inspect, test, and evaluate restorations:
  python pipeline.py "ข้อความทดสอบ"
  python pipeline.py --raw "เเละ o.o5" --gt "และ 0.05"
  python pipeline.py --file input.txt --output restored.txt
"""

import argparse
import difflib
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from pipeline import DuckerOCRPipeline, RestorationTrace, EvaluationPairResult


def format_terminal_diff(orig: str, restored: str) -> str:
    """Formats inline colored diff for terminal output."""
    s = difflib.SequenceMatcher(None, orig, restored)
    out = []
    # ANSI escape codes
    RED = "\033[91m"
    GREEN = "\033[92m"
    RESET = "\033[0m"

    for tag, i1, i2, j1, j2 in s.get_opcodes():
        orig_part = orig[i1:i2]
        rest_part = restored[j1:j2]
        if tag == "equal":
            out.append(orig_part)
        elif tag == "replace":
            out.append(f"{RED}[-{orig_part}-]{RESET}{GREEN}[+{rest_part}+]{RESET}")
        elif tag == "delete":
            out.append(f"{RED}[-{orig_part}-]{RESET}")
        elif tag == "insert":
            out.append(f"{GREEN}[+{rest_part}+]{RESET}")
    return "".join(out)


def print_trace_box(trace: RestorationTrace):
    """Prints a structured inspection box of all pipeline stages."""
    print("\n" + "=" * 70)
    print(" DuckerOCR Restoration Inspection Trace")
    print("=" * 70)
    print(f" Raw Input    : {trace.raw_input}")
    print(f" Stage 1 (NFC): {trace.stage1_output}")
    print(f" Stage 1.5    : {trace.stage1_5_output}")
    print(f" Router       : Zone={trace.router_zone} (Risk={trace.router_risk_score:.3f})")
    if trace.model_raw_output is not None:
        print(f" ByT5 Neural  : {trace.model_raw_output}")
    else:
        print(f" ByT5 Neural  : [BYPASSED]")
    print(f" Guard Status : {trace.guard_status}")
    print(f" Final Result : {trace.final_output}")
    print(f" Stages Used  : {' -> '.join(trace.applied_stages) if trace.applied_stages else 'NONE'}")
    print(f" Latency      : {trace.latency_ms:.2f} ms")
    print("-" * 70)
    print(f" Visual Diff  : {format_terminal_diff(trace.raw_input, trace.final_output)}")
    print("=" * 70 + "\n")


def print_eval_box(res: EvaluationPairResult):
    """Prints a structured benchmark evaluation box."""
    print("\n" + "=" * 70)
    print(" DuckerOCR Pair Benchmark Evaluation")
    print("=" * 70)
    print(f" Raw OCR       : {res.raw_ocr}")
    print(f" Restored OCR  : {res.restored_ocr}")
    print(f" Ground Truth  : {res.ground_truth}")
    print("-" * 70)
    print(f" Raw CER       : {res.raw_cer * 100:.2f}%")
    print(f" Restored CER  : {res.restored_cer * 100:.2f}%")
    delta_sign = "-" if res.cer_delta > 0 else "+"
    print(f" CER Delta     : {delta_sign}{abs(res.cer_delta) * 100:.2f}%")
    print(f" Relative Red. : {res.relative_cer_reduction:+.2f}%")
    print(f" Overcorrected : {'YES [ALERT]' if res.is_overcorrected else 'NO [SAFE]'}")
    print(f" DPR Preserved : {'YES [100%]' if res.dpr_preserved else 'NO [DEGRADED]'}")
    print(f" Guard Reverted: {'YES' if res.guard_reverted else 'NO'}")
    print(f" Total Latency : {res.trace.latency_ms:.2f} ms")
    print("-" * 70)
    print(f" Diff to GT    : {format_terminal_diff(res.restored_ocr, res.ground_truth)}")
    print("=" * 70 + "\n")


def main():
    parser = argparse.ArgumentParser(description="DuckerOCR-Restore-Thai Pipeline CLI")
    parser.add_argument("text", nargs="?", default=None, help="Text string to restore")
    parser.add_argument("--raw", help="Raw OCR text to evaluate alongside --gt")
    parser.add_argument("--gt", help="Ground Truth text to evaluate alongside --raw")
    parser.add_argument("--file", "-f", help="Input text or markdown file to restore")
    parser.add_argument("--output", "-o", help="Output file path for restored text")
    parser.add_argument("--no-stage1-5", action="store_true", help="Ablation: Disable Stage 1.5 Confusion Matrix")
    parser.add_argument("--no-router", action="store_true", help="Ablation: Disable Router (Force Neural)")
    parser.add_argument("--no-neural", action="store_true", help="Ablation: Disable Neural ByT5 Model")
    parser.add_argument("--no-guard", action="store_true", help="Ablation: Disable Semantic Guard")
    parser.add_argument("--model-path", help="Path to custom ByT5 model directory")

    args = parser.parse_args()

    pipeline = DuckerOCRPipeline(
        model_path=args.model_path,
        enable_stage1_5=not args.no_stage1_5,
        enable_router=not args.no_router,
        enable_neural=not args.no_neural,
        enable_guard=not args.no_guard,
    )

    # 1. Pair Evaluation Mode
    if args.raw and args.gt:
        eval_res = pipeline.evaluate_pair(args.raw, args.gt)
        print_eval_box(eval_res)
        return

    # 2. File Processing Mode
    if args.file:
        input_path = Path(args.file)
        if not input_path.exists():
            print(f"Error: File not found: {args.file}")
            sys.exit(1)
        raw_content = input_path.read_text(encoding="utf-8")
        restored = pipeline.restore_document(raw_content)
        if args.output:
            Path(args.output).write_text(restored, encoding="utf-8")
            print(f"Saved restored document to: {args.output}")
        else:
            print(restored)
        return

    # 3. Interactive / Single String Mode
    text_to_process = args.text
    if not text_to_process:
        # Default sample if nothing provided
        text_to_process = "เเละ o.o5 บาท มีจำนๅน 1,OOO ชิ้u"

    trace = pipeline.restore_line(text_to_process)
    print_trace_box(trace)


if __name__ == "__main__":
    main()
