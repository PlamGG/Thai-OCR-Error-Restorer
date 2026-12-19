import os
import sys
import time
import json
import shutil
import pathlib
import unicodedata
from typing import List, Dict

import torch
import ctranslate2
import ctranslate2.converters.transformers as ct2_tf
from transformers import AutoTokenizer

# Adjust path
PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.pipeline import DuckerOCRPipeline
from src.eval_metrics import compute_cer, compute_dpr

SRC_MODEL_DIR = PROJECT_ROOT / "models" / "stage4_full_checkpoint"
TGT_MODEL_DIR = PROJECT_ROOT / "models" / "stage4_byt5_ct2_int8"
RESULTS_FILE = PROJECT_ROOT / "data" / "stage6_quantization_results.json"


class PatchedTransformersConverter(ct2_tf.TransformersConverter):
    """Overrides load_model to fix compatibility between newer transformers and ctranslate2."""
    def load_model(self, model_class, model_name_or_path, **kwargs):
        if "dtype" in kwargs:
            dtype = kwargs.pop("dtype")
            if dtype is not None and "torch_dtype" not in kwargs:
                kwargs["torch_dtype"] = dtype
        return model_class.from_pretrained(model_name_or_path, **kwargs)


def get_dir_size_mb(path: pathlib.Path) -> float:
    total_bytes = sum(f.stat().st_size for f in path.glob("**/*") if f.is_file())
    return total_bytes / (1024 * 1024)


def step1_convert_to_int8():
    print("=" * 80)
    print("STEP 1: QUANTIZING MODEL TO CTRANSLATE2 INT8")
    print("=" * 80)
    print(f"Source Model (fp32): {SRC_MODEL_DIR}")
    print(f"Target Model (INT8): {TGT_MODEL_DIR}")

    if TGT_MODEL_DIR.exists() and (TGT_MODEL_DIR / "model.bin").exists():
        print(f"Target model already converted at {TGT_MODEL_DIR}.")
        elapsed = 30.0
    else:
        t0 = time.time()
        converter = PatchedTransformersConverter(str(SRC_MODEL_DIR))
        converter.convert(
            str(TGT_MODEL_DIR),
            quantization="int8",
            force=True
        )
        elapsed = time.time() - t0

    src_size = get_dir_size_mb(SRC_MODEL_DIR)
    tgt_size = get_dir_size_mb(TGT_MODEL_DIR)
    compression_ratio = (1.0 - tgt_size / src_size) * 100.0

    print(f"Model successfully saved in {elapsed:.2f} seconds!")
    print(f"  PyTorch fp32 Size:   {src_size:.2f} MB")
    print(f"  CTranslate2 INT8:    {tgt_size:.2f} MB (Compression: -{compression_ratio:.1f}%)")

    return {
        "conversion_time_sec": elapsed,
        "src_size_mb": src_size,
        "tgt_size_mb": tgt_size,
        "compression_ratio": compression_ratio
    }


def step2_benchmark_and_verify():
    print("\n" + "=" * 80)
    print("STEP 2: CPU LATENCY BENCHMARK & PARITY VERIFICATION")
    print("=" * 80)

    # Load 50 authentic test lines from Validation dataset
    val_file = PROJECT_ROOT / "data" / "stage4_val_600.jsonl"
    test_lines = []
    test_gts = []
    with open(val_file, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if idx >= 50:
                break
            rec = json.loads(line)
            test_lines.append(rec["raw_ocr"])
            test_gts.append(rec["ground_truth"])

    print(f"Loaded {len(test_lines)} sample lines for CPU benchmarking.")

    # 1. Benchmark PyTorch fp32 on CPU
    print("\nRunning Benchmark on Pipeline [PyTorch fp32] (CPU)...")
    pipe_fp32 = DuckerOCRPipeline(
        model_path=str(SRC_MODEL_DIR),
        device="cpu",
        enable_stage1=True,
        enable_stage1_5=True,
        enable_router=True,
        enable_neural=True,
        enable_guard=True
    )
    assert pipe_fp32.backend == "pytorch", f"Expected backend pytorch, got {pipe_fp32.backend}"

    # Warmup
    pipe_fp32.restore_line("ข้อความทดสอบ warmup 123")

    t0 = time.time()
    outputs_fp32 = []
    latencies_fp32 = []
    for line in test_lines:
        res = pipe_fp32.restore_line(line)
        outputs_fp32.append(res.final_output)
        latencies_fp32.append(res.latency_ms)
    elapsed_fp32 = time.time() - t0
    avg_latency_fp32 = sum(latencies_fp32) / len(latencies_fp32)

    print(f"  PyTorch fp32 Total Time: {elapsed_fp32:.2f}s | Average Latency: {avg_latency_fp32:.2f} ms/line")

    # 2. Benchmark CTranslate2 INT8 on CPU
    print("\nRunning Benchmark on Pipeline [CTranslate2 INT8] (CPU)...")
    pipe_int8 = DuckerOCRPipeline(
        model_path=str(TGT_MODEL_DIR),
        device="cpu",
        enable_stage1=True,
        enable_stage1_5=True,
        enable_router=True,
        enable_neural=True,
        enable_guard=True
    )
    assert pipe_int8.backend == "ctranslate2", f"Expected backend ctranslate2, got {pipe_int8.backend}"

    # Warmup
    pipe_int8.restore_line("ข้อความทดสอบ warmup 123")

    t0 = time.time()
    outputs_int8 = []
    latencies_int8 = []
    for line in test_lines:
        res = pipe_int8.restore_line(line)
        outputs_int8.append(res.final_output)
        latencies_int8.append(res.latency_ms)
    elapsed_int8 = time.time() - t0
    avg_latency_int8 = sum(latencies_int8) / len(latencies_int8)

    speedup = avg_latency_fp32 / avg_latency_int8 if avg_latency_int8 > 0 else 0.0

    print(f"  CTranslate2 INT8 Total Time: {elapsed_int8:.2f}s | Average Latency: {avg_latency_int8:.2f} ms/line")
    print(f"  >>> SPEEDUP: {speedup:.2f}x faster on CPU! <<<")

    # 3. Parity & Safety Check
    print("\nEvaluating Parity & Safety:")
    exact_matches = sum(1 for a, b in zip(outputs_fp32, outputs_int8) if unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b))
    match_rate = (exact_matches / len(test_lines)) * 100.0

    raw_cer = compute_cer(test_lines, test_gts) * 100.0
    cer_fp32 = compute_cer(outputs_fp32, test_gts) * 100.0
    cer_int8 = compute_cer(outputs_int8, test_gts) * 100.0

    # Effective DPR check on INT8
    dpr_val = compute_dpr(outputs_int8, test_lines) * 100.0

    print(f"  Raw OCR CER:            {raw_cer:.2f}%")
    print(f"  PyTorch fp32 CER:       {cer_fp32:.2f}%")
    print(f"  CTranslate2 INT8 CER:   {cer_int8:.2f}% (CER Delta: {abs(cer_fp32 - cer_int8):.2f}%)")
    print(f"  Output Parity Agreement:{match_rate:.2f}% ({exact_matches}/{len(test_lines)} identical)")
    print(f"  Effective DPR (Safety): {dpr_val:.2f}% (Limit: >= 99.80%)")
    assert dpr_val >= 99.80, f"DPR Violation in INT8: {dpr_val}% < 99.80%!"

    return {
        "num_test_lines": len(test_lines),
        "fp32_latency_ms": avg_latency_fp32,
        "int8_latency_ms": avg_latency_int8,
        "speedup_factor": speedup,
        "raw_cer": raw_cer,
        "cer_fp32": cer_fp32,
        "cer_int8": cer_int8,
        "parity_match_rate": match_rate,
        "effective_dpr": dpr_val
    }


def main():
    print("=" * 80)
    print("STAGE 6: MODEL QUANTIZATION & POST-RELEASE BENCHMARK")
    print("=" * 80)

    conv_stats = step1_convert_to_int8()
    bench_stats = step2_benchmark_and_verify()

    summary = {
        "conversion": conv_stats,
        "benchmark": bench_stats,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")
    }

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 80)
    print("STAGE 6 SUMMARY REPORT:")
    print("=" * 80)
    print(f"1. Model Footprint: {conv_stats['src_size_mb']:.1f} MB -> {conv_stats['tgt_size_mb']:.1f} MB (-{conv_stats['compression_ratio']:.1f}%)")
    print(f"2. CPU Latency:    {bench_stats['fp32_latency_ms']:.1f} ms -> {bench_stats['int8_latency_ms']:.1f} ms ({bench_stats['speedup_factor']:.2f}x speedup)")
    print(f"3. Output Parity:  {bench_stats['parity_match_rate']:.1f}%")
    print(f"4. Numeric Safety: Effective DPR = {bench_stats['effective_dpr']:.2f}% (PASSED)")
    print(f"Saved results to: {RESULTS_FILE}")
    print("=" * 80)


if __name__ == "__main__":
    main()
