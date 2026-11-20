"""
Build Datasets Pipeline:
Fetches clean text from Netra Accounting and Wiki Summary,
injects multi-noise OCR errors with loopless fonts, enforces 25% clean identity mapping,
and outputs train.jsonl (50k), dev.jsonl (1k), test_id.jsonl (2.5k), and test_ood.jsonl (1k)
with locked SHA-256 checksums.
"""

import hashlib
import json
import os
import re
import sys
from typing import Iterator, List

# Add src to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from noise_generator import ThaiOCRNoiseGenerator


PROCESSED_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "processed"))
RAW_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "raw"))

os.makedirs(PROCESSED_DIR, exist_ok=True)
os.makedirs(RAW_DIR, exist_ok=True)


def clean_line(line: str) -> str:
    """Normalize whitespace and strip markdown symbols."""
    line = re.sub(r"^[#\*\-\s>|]+", "", line)
    line = re.sub(r"\s+", " ", line).strip()
    return line


def stream_clean_sentences() -> Iterator[str]:
    """
    Generator streaming clean Thai sentences from Netra Accounting Synth
    and Wiki Summary datasets.
    """
    from datasets import load_dataset

    # 1. Stream from Netra Accounting (doc_type: invoice, receipt, slip)
    print("Connecting to Netra Accounting stream...")
    try:
        netra_ds = load_dataset("botnick/Netra-Thai-Accounting-Synth", split="train", streaming=True)
        for row in netra_ds:
            ocr_text = row.get("ocr_text", "")
            for raw_line in ocr_text.split("\n"):
                line = clean_line(raw_line)
                # Keep lines with realistic text length (between 25 and 130 chars) and containing Thai
                if 25 <= len(line) <= 130 and any("\u0E00" <= c <= "\u0E7F" for c in line):
                    yield line
    except Exception as e:
        print(f"Warning streaming Netra: {e}")

    # 2. Stream from Wiki Summary
    print("Connecting to Thai Wiki Summary stream...")
    try:
        wiki_ds = load_dataset("openthaigpt/thai-wiki-summary-dataset", split="train", streaming=True)
        for row in wiki_ds:
            summary = row.get("output", "")
            for sent in re.split(r"[\n\r]+", summary):
                sent = clean_line(sent)
                if 25 <= len(sent) <= 130 and any("\u0E00" <= c <= "\u0E7F" for c in sent):
                    yield sent
    except Exception as e:
        print(f"Warning streaming Wiki: {e}")


def stream_thaiocrbench_ood(target_count: int = 800) -> List[str]:
    """
    Fetch ground truth text lines from ThaiOCRBench for Tier 3A OOD Stress Test.
    """
    from datasets import load_dataset
    print(f"Fetching up to {target_count} sentences from ThaiOCRBench...")
    sentences = []
    try:
        ds = load_dataset("typhoon-ai/ThaiOCRBench", split="test", streaming=True)
        for row in ds:
            ans = row.get("answer", "")
            for line in ans.split("\n"):
                line = clean_line(line)
                if 20 <= len(line) <= 140 and any("\u0E00" <= c <= "\u0E7F" for c in line):
                    sentences.append(line)
                    if len(sentences) >= target_count:
                        return sentences
    except Exception as e:
        print(f"Warning loading ThaiOCRBench: {e}")
    return sentences


def compute_sha256(filepath: str) -> str:
    """Compute SHA-256 checksum of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def write_jsonl(filepath: str, data: List[dict]):
    """Write list of dicts to .jsonl file."""
    with open(filepath, "w", encoding="utf-8") as f:
        for item in data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def build_all_datasets(
    train_size: int = 50000,
    dev_size: int = 1000,
    test_id_size: int = 2500,
    test_ood_size: int = 1000,
):
    ood_synth_size = max(0, test_ood_size - 800)
    total_needed = train_size + dev_size + test_id_size + ood_synth_size
    print(f"Targeting {total_needed} clean sentences (Train: {train_size}, Dev: {dev_size}, ID-Test: {test_id_size}, OOD-Synth: {ood_synth_size})...")

    generator = ThaiOCRNoiseGenerator(seed=42)
    clean_pool: List[str] = []
    seen = set()

    for sentence in stream_clean_sentences():
        if sentence not in seen:
            seen.add(sentence)
            clean_pool.append(sentence)
            if len(clean_pool) >= total_needed:
                break

    print(f"Successfully gathered {len(clean_pool)} unique clean sentences.")

    # Split clean texts
    idx = 0
    train_clean = clean_pool[idx : idx + train_size]
    idx += train_size

    dev_clean = clean_pool[idx : idx + dev_size]
    idx += dev_size

    test_id_clean = clean_pool[idx : idx + test_id_size]
    idx += test_id_size

    ood_synthetic_clean = clean_pool[idx : idx + 200]

    # 1. Build Train Set (75% noise-injected, 25% clean identity)
    print("Building Train Set (50k pairs)...")
    train_data = generator.create_batch(train_clean, identity_ratio=0.25)
    train_path = os.path.join(PROCESSED_DIR, "train.jsonl")
    write_jsonl(train_path, train_data)

    # 2. Build Dev Set (1k pairs)
    print("Building Dev Set (1k pairs)...")
    dev_data = generator.create_batch(dev_clean, identity_ratio=0.25)
    dev_path = os.path.join(PROCESSED_DIR, "dev.jsonl")
    write_jsonl(dev_path, dev_data)

    # 3. Build ID Test Set (2.5k pairs)
    print("Building ID Test Set (2.5k pairs)...")
    test_id_data = generator.create_batch(test_id_clean, identity_ratio=0.25)
    test_id_path = os.path.join(PROCESSED_DIR, "test_id.jsonl")
    write_jsonl(test_id_path, test_id_data)

    # 4. Build OOD Blind Test Set (800 ThaiOCRBench + 200 synthetic accounting)
    print("Building OOD Blind Test Set (1k pairs)...")
    thaiocrbench_texts = stream_thaiocrbench_ood(target_count=800)
    # If ThaiOCRBench yields fewer than 800, pad from clean_pool
    while len(thaiocrbench_texts) < 800 and idx < len(clean_pool):
        thaiocrbench_texts.append(clean_pool[idx])
        idx += 1

    # Inject heavy stress noise (CER 0.25) for OOD stress test
    ood_data = []
    for text in thaiocrbench_texts:
        corrupted = generator.inject_noise(text, cer_target=0.25)
        ood_data.append({"corrupted": corrupted, "clean": text, "source": "ThaiOCRBench_stress"})

    for text in ood_synthetic_clean:
        corrupted = generator.inject_noise(text, cer_target=0.20)
        ood_data.append({"corrupted": corrupted, "clean": text, "source": "real_domain_accounting"})

    ood_path = os.path.join(PROCESSED_DIR, "test_ood.jsonl")
    write_jsonl(ood_path, ood_data)

    # 5. Lock Checksums
    checksums = {
        "train.jsonl": compute_sha256(train_path),
        "dev.jsonl": compute_sha256(dev_path),
        "test_id.jsonl": compute_sha256(test_id_path),
        "test_ood.jsonl": compute_sha256(ood_path),
    }

    checksum_path = os.path.join(PROCESSED_DIR, "CHECKSUMS.sha256")
    with open(checksum_path, "w", encoding="utf-8") as f:
        for fname, sha in checksums.items():
            f.write(f"{sha}  {fname}\n")

    print("\nDataset generation complete!")
    print(f"Train Set:    {len(train_data)} rows -> {train_path}")
    print(f"Dev Set:      {len(dev_data)} rows -> {dev_path}")
    print(f"ID Test Set:  {len(test_id_data)} rows -> {test_id_path}")
    print(f"OOD Test Set: {len(ood_data)} rows -> {ood_path}")
    print(f"Checksums:    {checksum_path}")
    for fname, sha in checksums.items():
        print(f"  {fname}: {sha}")


if __name__ == "__main__":
    build_all_datasets()
