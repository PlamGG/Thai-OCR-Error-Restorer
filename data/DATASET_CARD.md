---
language:
- th
- en
license: cc-by-sa-4.0
tags:
- ocr
- thai-ocr-benchmark
- post-ocr-correction
- byt5
- thai-nlp
size_categories:
- 1K<n<10K
task_categories:
- text2text-generation
dataset_info:
  features:
  - name: domain
    dtype: string
  - name: raw_ocr
    dtype: string
  - name: ground_truth
    dtype: string
  - name: is_identity
    dtype: bool
  - name: engine
    dtype: string
  - name: model_version
    dtype: string
  splits:
  - name: train
    num_bytes: 1305876
    num_examples: 3400
  - name: validation
    num_bytes: 230666
    num_examples: 600
---

# Thai-OCR-Error: Authentic Thai OCR Error Restoration Dataset (4,000 Pairs)

**Thai-OCR-Error** is a curated dataset of **4,000 authentic Thai OCR error-correction line pairs**, extracted and aligned from real scanned document images in `typhoon-ai/ThaiOCRBench` using the `iapp/OpenThai2.0-OCR-Text` engine. It is specifically designed to train and benchmark byte-level and character-level models for Thai Post-OCR Error Restoration across four high-value enterprise domains: Government, Finance, Academic, and Retail.

* **Pretrained Restorer Model:** [DuckerMaster/DuckerOCR-Thai-Restore](https://huggingface.co/DuckerMaster/DuckerOCR-Thai-Restore) (Includes `DuckerOCR-Thai-Restore-Base` and `DuckerOCR-Thai-Restore-INT8` variants)

---

## Dataset Description & Motivation

Optical Character Recognition for the Thai script presents distinct typographic and orthographic hurdles due to its 4-tier vertical stacking (base consonants, sub-vowels, upper vowels, and tone marks):
1. **Vertical Diacritic Dropping:** Floating vowels and tone marks are frequently dropped or scrambled in order (`ส ินทรัพย์`, `บ ริ ษัท`).
2. **Loopless Font Confusions:** Modern minimalist corporate fonts lack traditional loops (หัวอักษร), leading OCR engines to confuse Thai consonants with Latin characters (`u` for `น`, `w` for `ม`, `s` for `ร`).
3. **Compound Glyph Fragmentation:** Dual-part vowels often fracture into non-standard Unicode codepoints (`เ` + `เ` instead of `แ`, or `ํ` + `า` instead of `ำ`).
4. **Erratic Ghost Spacing:** Word boundary defragmentation where scanners introduce arbitrary whitespace inside words.

This corpus provides aligned, authentic `(raw_ocr, ground_truth)` pairs reflecting real-world scanner noise rather than artificial uniform character flips.

---

## Dataset Structure & Splits

The dataset is partitioned into two distinct splits:

| Split | Number of Pairs | Clean Identity Pairs (25%) | Primary Role |
| :--- | :---: | :---: | :--- |
| **train** (`stage4_train_4000.jsonl`) | **3,400** | 850 pairs (100% clean) | Model training with identity regularisation |
| **validation** (`stage4_val_600.jsonl`) | **600** | — (150 pairs / domain balanced) | Unbiased out-of-sample checkpoint evaluation |
| **Total** | **4,000** | **850 pairs** | Verified Cross-Line Error Rate: **0.00%** |

### Domain Distribution
The 4,000 pairs represent four major document domains:
* **Government & Legal:** Royal Thai Government Gazettes, official memorandums, ministerial regulations, formal Thai Sarabun fonts.
* **Finance & Accounting:** Balance sheets, income statements, invoices, accounting tables, numerical currency columns.
* **Academic & General:** Textbooks, research journals, publication abstracts, standard serif and sans-serif typography.
* **Retail & Food:** Thermal receipt slips, restaurant menus, product invoices, loopless modern fonts.

---

## Scientific Rationale: 25% Clean Identity Pairs

Following findings from the Swedish ByT5 Newspaper Correction research (*LaTeCH-CLfL 2024*), training post-OCR models exclusively on corrupted sentences causes severe **Overcorrection**—a failure mode where the model mutates text that was already recognized correctly.

To prevent overcorrection, the training split incorporates **25.0% Clean Identity Pairs (850 pairs)** where `raw_ocr == ground_truth`. This teaches the model to act as a conservative bypass when text is already clean. Consequently, models trained on this corpus achieve an ultra-low **0.80% Overcorrection Rate on In-Domain data** and **0.00% on blind Fresh Holdout documents**.

---

## Data Curation & Verification Protocol

1. **Monotonic Line Alignment:** Extracted lines were aligned using Dynamic Time Warping (DTW) with Levenshtein cost matrices, discarding low-confidence or non-monotonic line jumps.
2. **Cross-Line Verification:** A randomized human audit of 100 sample pairs confirmed a **0.00% Cross-Line Error Rate** (zero vertical misalignment).
3. **De-biasing & Deduplication:** Near-duplicate line pairs exceeding a Levenshtein similarity ratio of $\ge 0.85$ and 8-gram Jaccard coefficient $> 0.30$ were de-duplicated.
4. **Zero Data Contamination:** 
   * **20 In-Domain Test Documents (569 lines)** and **10 Blind Fresh Holdout Documents (321 lines)** were quarantined and permanently blacklisted prior to harvesting.
   * Cross-split overlap of document IDs is strictly **0.00%**.

---

## Data Schema & Field Definitions

Each record in the dataset contains the following attributes:

| Field Name | Type | Description |
| :--- | :---: | :--- |
| `domain` | `string` | Source document domain (`Government`, `Finance`, `Academic`, `Retail`) |
| `raw_ocr` | `string` | Corrupted text string emitted by the OCR engine |
| `ground_truth` | `string` | Verified, authoritative ground truth text |
| `is_identity` | `bool` | `true` if `raw_ocr == ground_truth` (clean regulariser), else `false` |
| `engine` | `string` | Upstream OCR engine used for extraction (`OpenThai2.0-OCR-Text`) |
| `model_version` | `string` | Pipeline curation version (`v1.0.0`) |

### JSON Record Example

```json
{
  "domain": "Government",
  "raw_ocr": "เเกลากล่อม บวิษัท จำกัต ยอดเงิu 1,500.50 uาท",
  "ground_truth": "แกลากล่อม บริษัท จำกัด ยอดเงิน 1,500.50 บาท",
  "is_identity": false,
  "engine": "OpenThai2.0-OCR-Text",
  "model_version": "v1.0.0"
}
```

---

## How to Load the Dataset (1 Line)

### Using the Hugging Face `datasets` Library
```python
from datasets import load_dataset

# Load directly from the Hugging Face Hub
dataset = load_dataset("DuckerMaster/Thai-OCR-Error")

# Access train and validation splits
train_data = dataset["train"]
val_data = dataset["validation"]

print(f"Train count: {len(train_data)}")
print(f"Validation count: {len(val_data)}")
print("Sample record:", train_data[0])
```

---

## Privacy & PDPA Compliance

The dataset contains no Personally Identifiable Information (PII) from private individuals:
* All source documents originate from public government publications, synthetic accounting templates, public domain academic texts, and anonymous business receipts.
* Personal addresses, national identification numbers, and individual names were removed or masked prior to release.

---

## Licensing & Attribution

* **Dataset License:** Released under the **[Creative Commons Attribution-ShareAlike 4.0 International (CC-BY-SA-4.0)](https://creativecommons.org/licenses/by-sa/4.0/)** license.
* **Source Attribution:** Derived from the **ThaiOCRBench** benchmark developed and published by **SCB 10X Co., Ltd. / Typhoon AI Team**. Any derivative works or distributions must provide attribution to SCB 10X Co., Ltd. and inherit the CC-BY-SA-4.0 license.

### Citation

```bibtex
@dataset{thai_ocr_error_dataset_2026,
  author = {DuckerMaster},
  title = {Thai-OCR-Error: Authentic Thai OCR Error Restoration Dataset},
  year = {2026},
  publisher = {Hugging Face},
  howpublished = {\url{https://huggingface.co/datasets/DuckerMaster/Thai-OCR-Error}}
}

@article{thaiocrbench2024,
  title = {ThaiOCRBench: A Comprehensive Benchmark for Thai Optical Character Recognition},
  author = {SCB 10X and Typhoon AI Team},
  year = {2024},
  journal = {arXiv preprint},
  publisher = {SCB 10X Co., Ltd.}
}
```
