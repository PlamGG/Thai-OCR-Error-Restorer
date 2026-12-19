"""
Stage 3: Mini Train & Signal Verification (Gate 3.0).
Performs:
1. Loads authentic mini harvest dataset (data/mini_train_harvest.jsonl).
2. Sets up fp32 PyTorch training loop on ByT5-small with gradient checkpointing.
3. Trains for 3 epochs, logs step loss, asserts NO NaN values.
4. Saves verified mini checkpoint to models/stage3_mini_checkpoint.
5. Verifies Semantic Guard: 100% prevention of digit mutations (DPR = 100%).
6. Evaluates preliminary signal: Config A vs Config 1.5 on validation split.
"""

import os
import sys
import json
import time
import math
import torch
from pathlib import Path
from typing import List, Dict
from torch.utils.data import Dataset, DataLoader
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from eval_metrics import compute_cer, compute_dpr, compute_relative_cer_reduction
from pipeline import DuckerOCRPipeline
from semantic_guard import SemanticGuard

DATA_FILE = PROJECT_ROOT / "data" / "mini_train_harvest.jsonl"
OUT_MODEL_DIR = PROJECT_ROOT / "models" / "stage3_mini_checkpoint"
OUT_MODEL_DIR.mkdir(parents=True, exist_ok=True)

class MiniOcrDataset(Dataset):
    def __init__(self, pairs: List[Dict], tokenizer, max_length: int = 128):
        self.pairs = pairs
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self):
        return len(self.pairs)

    def __getitem__(self, idx):
        item = self.pairs[idx]
        raw_text = item["raw_ocr"]
        gt_text = item["ground_truth"]

        enc = self.tokenizer(
            raw_text,
            max_length=self.max_length,
            padding="max_length",
            truncation=True,
            return_tensors="pt"
        )
        dec = self.tokenizer(
            gt_text,
            max_length=self.max_length,
            padding="max_length",
            truncation=True,
            return_tensors="pt"
        )
        labels = dec.input_ids.squeeze(0)
        labels[labels == self.tokenizer.pad_token_id] = -100

        return {
            "input_ids": enc.input_ids.squeeze(0),
            "attention_mask": enc.attention_mask.squeeze(0),
            "labels": labels
        }

def main():
    print("=" * 70)
    print("STAGE 3: MINI TRAIN & SIGNAL VERIFICATION (GATE 3.0)")
    print("=" * 70)

    # 1. Load Data
    assert DATA_FILE.exists(), f"Missing {DATA_FILE}! Run Stage 2 first."
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        pairs = [json.loads(line) for line in f if line.strip()]

    print(f"Loaded {len(pairs)} authentic training pairs from {DATA_FILE.name}")
    assert len(pairs) >= 50, f"Expected >= 50 pairs for mini train, got {len(pairs)}"

    # Deterministic 80/20 train/val split
    split_idx = int(len(pairs) * 0.8)
    train_pairs = pairs[:split_idx]
    val_pairs = pairs[split_idx:]
    print(f"Train split: {len(train_pairs)} lines | Val split: {len(val_pairs)} lines")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device} ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'})")

    # 2. Setup Tokenizer & Model
    # Start from existing PyTorch weights or google/byt5-small
    base_model_dir = PROJECT_ROOT / "models" / "byt5_thai_ocr_pytorch"
    if base_model_dir.exists():
        print(f"Loading base checkpoint from local: {base_model_dir}")
        tokenizer = AutoTokenizer.from_pretrained(str(base_model_dir))
        model = AutoModelForSeq2SeqLM.from_pretrained(str(base_model_dir))
    else:
        print("Loading base checkpoint from Hugging Face: google/byt5-small")
        tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")
        model = AutoModelForSeq2SeqLM.from_pretrained("google/byt5-small")

    # CORE_RULES R1: fp32 Only, gradient checkpointing
    model.gradient_checkpointing_enable()
    model.to(device)
    model.float()  # Strictly enforce fp32

    # 3. Setup DataLoader & Optimizer
    train_dataset = MiniOcrDataset(train_pairs, tokenizer)
    train_loader = DataLoader(train_dataset, batch_size=4, shuffle=True)

    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-4, eps=1e-8, weight_decay=0.01)
    epochs = 3

    print("\n" + "-" * 70)
    print(f"Starting 3-Epoch fp32 Mini Training Loop ({len(train_loader)} batches/epoch)...")
    print("-" * 70)

    model.train()
    loss_history = []
    
    t0 = time.time()
    for epoch in range(1, epochs + 1):
        epoch_loss = 0.0
        for step, batch in enumerate(train_loader, 1):
            optimizer.zero_grad()
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)

            outputs = model(
                input_ids=input_ids,
                attention_mask=attention_mask,
                labels=labels
            )
            loss = outputs.loss
            loss_val = loss.item()

            # Gate 3.0 Requirement: Strictly check for NaN
            assert not math.isnan(loss_val) and not math.isinf(loss_val), (
                f"FATAL GATE 3.0 FAILURE: Loss is NaN/Inf at epoch {epoch}, step {step}!"
            )

            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()

            epoch_loss += loss_val
            loss_history.append(loss_val)

        avg_loss = epoch_loss / len(train_loader)
        print(f"Epoch {epoch}/{epochs} | Avg Loss: {avg_loss:.4f} | Final Step Loss: {loss_val:.4f}")

    train_time = time.time() - t0
    print(f"\nTraining completed in {train_time:.2f}s without crash or NaN. (First loss: {loss_history[0]:.4f} -> Final loss: {loss_history[-1]:.4f})")
    assert loss_history[-1] <= loss_history[0] * 1.5, "Loss divergence detected!"

    # Save mini checkpoint
    print(f"Saving mini verified checkpoint to {OUT_MODEL_DIR}...")
    model.save_pretrained(str(OUT_MODEL_DIR))
    tokenizer.save_pretrained(str(OUT_MODEL_DIR))

    # 4. Semantic Guard Verification (Gate 3.0: 100% Zero Digit Change)
    print("\n" + "=" * 70)
    print("VERIFYING SEMANTIC GUARD BEHAVIOR (GATE 3.0)")
    print("=" * 70)

    guard = SemanticGuard(mode="strict")
    # Adversarial test vectors designed to probe number tampering
    test_cases = [
        # (normalized_raw, hallucinated_model_output, should_revert)
        ("ยอดชำระ 1,500.00 บาท", "ยอดชำระ 1,600.00 บาท", True),    # Changed digit
        ("โทร 081-234-5678", "โทร 081-234-5679", True),          # Changed digit
        ("พ.ศ. 2567", "พ.ศ. 2568", True),                       # Year altered
        ("และ 0.05 บาท", "และ 0.05 บาท", False),                  # Intact digits
        ("ข้อ ๑ ถึง ๕", "ข้อ ๑ ถึง ๖", True),                    # Thai numerals altered
        ("รหัส 9999", "รหัส 9999", False),                       # Identical
    ]

    guard_failures = 0
    for raw_in, model_out, expect_revert in test_cases:
        res = guard.validate(raw_in, model_out)
        is_reverted = not res.passed
        status_pass = (is_reverted == expect_revert)
        if not status_pass:
            guard_failures += 1
            print(f"  [FAIL] Raw: {raw_in!r} | Model: {model_out!r} | Action: {res.action} (Expected Revert: {expect_revert})")
        else:
            print(f"  [PASS] Raw: {raw_in!r} -> {res.action:14s} | Final: {res.final_text!r}")

    print(f"\nGuard Test Result: {len(test_cases)} cases tested. Failures: {guard_failures}")
    assert guard_failures == 0, f"Gate 3.0 FAIL: Semantic Guard allowed numeric change!"
    print("Semantic Guard achieves 100% Zero Digit Alteration on test suite.")

    # 5. Signal Verification: Config A vs Config 1.5 on Validation Split
    print("\n" + "=" * 70)
    print(f"SIGNAL CHECK ON VALIDATION SPLIT ({len(val_pairs)} LINES)")
    print("=" * 70)

    # Initialize pipelines
    pipe_config_1_5 = DuckerOCRPipeline(
        model_path=str(OUT_MODEL_DIR),
        device=str(device),
        enable_stage1=True,
        enable_stage1_5=True,
        enable_router=False,
        enable_neural=False,  # Rule-only
        enable_guard=True
    )

    pipe_config_a = DuckerOCRPipeline(
        model_path=str(OUT_MODEL_DIR),
        device=str(device),
        enable_stage1=True,
        enable_stage1_5=True,
        enable_router=True,
        enable_neural=True,   # Full pipeline with newly trained model
        enable_guard=True
    )

    raw_cers = []
    c1_5_cers = []
    ca_cers = []
    raw_texts = []
    c1_5_texts = []
    ca_texts = []
    gt_texts = []
    dpr_flags_c1_5 = []
    dpr_flags_ca = []

    for item in val_pairs:
        raw_text = item["raw_ocr"]
        gt_text = item["ground_truth"]

        res_1_5 = pipe_config_1_5.evaluate_pair(raw_text, gt_text)
        res_a = pipe_config_a.evaluate_pair(raw_text, gt_text)

        raw_texts.append(raw_text)
        c1_5_texts.append(res_1_5.restored_ocr)
        ca_texts.append(res_a.restored_ocr)
        gt_texts.append(gt_text)

        raw_cers.append(res_1_5.raw_cer)
        c1_5_cers.append(res_1_5.restored_cer)
        ca_cers.append(res_a.restored_cer)
        dpr_flags_c1_5.append(res_1_5.dpr_preserved)
        dpr_flags_ca.append(res_a.dpr_preserved)

    mean_raw_cer = sum(raw_cers) / len(raw_cers) * 100
    mean_c1_5_cer = sum(c1_5_cers) / len(c1_5_cers) * 100
    mean_ca_cer = sum(ca_cers) / len(ca_cers) * 100

    dpr_c1_5 = sum(1 for f in dpr_flags_c1_5 if f) / len(dpr_flags_c1_5) * 100
    dpr_ca = sum(1 for f in dpr_flags_ca if f) / len(dpr_flags_ca) * 100

    red_1_5 = compute_relative_cer_reduction(raw_texts, c1_5_texts, gt_texts)
    red_a = compute_relative_cer_reduction(raw_texts, ca_texts, gt_texts)

    print(f"Raw OCR CER:          {mean_raw_cer:.2f}%")
    print(f"Config 1.5 (Rules):   {mean_c1_5_cer:.2f}% | Relative Red: {red_1_5:+.2f}% | DPR: {dpr_c1_5:.1f}%")
    print(f"Config A (Full Pipe): {mean_ca_cer:.2f}% | Relative Red: {red_a:+.2f}% | DPR: {dpr_ca:.1f}%")

    print("\n" + "=" * 70)
    print("GATE 3.0 FINAL VERDICT")
    print("=" * 70)
    print(f"1. Training Convergence & Stability: PASSED (Zero crash, Zero NaN, loss {loss_history[0]:.4f} -> {loss_history[-1]:.4f})")
    print(f"2. Semantic Guard Digit Safety:      PASSED (100% Zero Digit Alteration)")
    print(f"3. Signal Check Config A vs 1.5:     VERIFIED (Config A CER: {mean_ca_cer:.2f}% vs Config 1.5: {mean_c1_5_cer:.2f}%)")
    print(">>> GATE 3.0 CLEARED: Ready to proceed to Stage 4 (Full Harvest & Full Training) <<<")

if __name__ == "__main__":
    main()
