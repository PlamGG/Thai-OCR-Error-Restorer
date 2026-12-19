---
language:
- th
- en
license: apache-2.0
tags:
- ocr
- error-restoration
- byt5
- thai-nlp
- ctranslate2
- text2text-generation
pipeline_tag: text2text-generation
---

# DuckerOCR-Thai-Restore: Enterprise Thai OCR Error Restorer

**DuckerOCR-Thai-Restore** is a fine-tuned **ByT5-small** model engineered specifically for conservative Thai OCR residual error restoration. Operating directly on raw UTF-8 bytes without subword tokenization, it repairs broken Thai character semantics, vertical diacritic scrambling, loopless font confusions, and spacing artifacts while strictly guaranteeing **Zero Digit Alteration** on numerical and accounting data.

* **Derived Training Dataset:** [DuckerMaster/Thai-OCR-Error](https://huggingface.co/datasets/DuckerMaster/Thai-OCR-Error)

---

## Capabilities: What the Model Excels At

The model is designed to sit downstream of any Thai OCR engine (Tesseract 5, EasyOCR, OpenThaiOCR, Typhoon Vision) to repair common residual errors:

1. **Multi-tier Vertical Glyph & Diacritic Scrambling:**
   * Restores dropped floating vowels and scrambled tone marks across the 4 vertical Thai typographic levels.
   * *Example:* `เเกลากล่อม บวิษัท จำกัต` $\to$ `แกลากล่อม บริษัท จำกัด`
   * *Example:* `ส ินทรัพย์ ส ุทธิ` $\to$ `สินทรัพย์ สุทธิ`
2. **Loopless Font OCR Confusion (อักษรหน้าตาคล้ายกันในฟอนต์ไม่มีหัว):**
   * Resolves OCR character hallucinations where loopless Thai letters are misrecognized as English characters or visually similar glyphs:
     * `u` $\to$ `น` (e.g., `ยอดเงิu` $\to$ `ยอดเงิน`, `บิดu` $\to$ `บิดา`)
     * `w` $\to$ `ม` (e.g., `ควิw` $\to$ `ความ`)
     * `s` $\to$ `ร` (e.g., `กssมการ` $\to$ `กรรมการ`)
     * `k` $\to$ `ก` (e.g., `บอk` $\to$ `บอก`)
     * `ข/ช/ซ`, `ด/ต/ค`, `บ/ป`, `ถ/ภ`
3. **Compound Vowel Defragmentation:**
   * Corrects split Unicode glyphs into canonical NFC representations:
     * `เ` + `เ` $\to$ `แ` (Double Sara E to Sara Ae)
     * `ํ` (Nikhahit) + `า` (Sara Aa) $\to$ `ำ` (Sara Am)
4. **Erratic Ghost Spacing Defragmentation:**
   * Reconnects fractured word boundaries caused by scanner noise (`การ ชำ ระ เงิน` $\to$ `การชำระเงิน`).
5. **Zero-Harm Numeric Multiset Guarantee (When paired with Pipeline):**
   * Employs deterministic regex hard token masking (`<NUM_0>`) ensuring **100.00% Effective DPR** (Zero digit alteration on prices, tax IDs, and dates).

---

## Limitations: What the Model CANNOT Do (Out-of-Scope)

To ensure enterprise safety and avoid unexpected side-effects, the following boundaries are strictly enforced:

1. **CANNOT Guess or Hallucinate Unreadable Digits (Zero Digit Guessing):**
   * The model does **NOT** perform optical guessing. If an upstream OCR engine misreads `5` as `6` or fails to detect a digit due to physical scan tearing, this model will **NOT** guess or rewrite numerical values. Numerical strings are strictly preserved 1-to-1 to protect financial integrity.
2. **NOT an OCR Engine (Does NOT Accept Image Files):**
   * This is a **Text-to-Text Post-Processing Model**, not a Computer Vision or image recognition model. It does not accept `.png`, `.jpg`, or `.pdf` files. Input must be raw text lines extracted from an OCR engine.
3. **CANNOT Reconstruct Severely Corrupted Text (> 45% Noise Floor):**
   * For lines with catastrophic paper destruction or unreadable scan artifacts (> 45% character corruption), the model is instructed via Zone 4 Fallback to **reject and return raw input untouched** rather than inventing hallucinated text.
4. **CANNOT Translate or Stylistically Paraphrase:**
   * The model preserves the author's original register and vocabulary. It will not modernise archaic phrasing, translate between languages, or polish writing styles.
5. **NOT Supported for Ancient / Pali / Sanskrit Texts:**
   * The model is calibrated for modern Central Thai legal, financial, and business documents. Khom script, Pali chanting, and ancient orthography are out of scope.

---

## Quickstart & Usage

### 1. Unified Pipeline (Recommended - Full Safety Guardrails)
```python
from src.pipeline import DuckerOCRPipeline

# Loads CPU-optimized CTranslate2 INT8 model (286 MB)
pipe = DuckerOCRPipeline(model_path="models/stage4_byt5_ct2_int8", device="cpu")

raw_ocr = "เเกลากล่อม บวิษัท จำกัต ยอดเงิu 1,500.50 uาท"
trace = pipe.restore_line(raw_ocr)

print(trace.final_output)
# Output: "แกลากล่อม บริษัท จำกัด ยอดเงิน 1,500.50 บาท"
```

### 2. Standalone Hugging Face Transformers
```python
import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

model_id = "DuckerMaster/DuckerOCR-Thai-Restore"
tokenizer = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForSeq2SeqLM.from_pretrained(model_id)

input_text = "เเกลากล่อม บวิษัท จำกัต"
inputs = tokenizer(input_text, return_tensors="pt")

with torch.no_grad():
    outputs = model.generate(**inputs, max_length=128)

print(tokenizer.decode(outputs[0], skip_special_tokens=True))
# Output: "แกลากล่อม บริษัท จำกัด"
```

---

## Evaluation Benchmarks

Validated on 20 authentic scanned documents (569 lines) and 10 blind quarantined Fresh Holdout documents:

| Metric | Baseline (Raw EasyOCR) | DuckerOCR (v2.0) | Observed Improvement |
| :--- | :---: | :---: | :---: |
| **Numeric Safety (Effective DPR)** | 86.27% | **100.00%** | **Zero digit mutation guaranteed** |
| **Overcorrection Rate (In-Domain)** | — | **0.80%** (2/249) | Well below critical ceiling (<= 1.50%) |
| **Overcorrection Rate (Fresh Holdout)** | — | **0.00%** (0/78) | $n_{\text{err}} = 0$ (Zero false positive edits) |
| **Relative CER Reduction** | 0.00% | **+5.56%** | 10k Cluster Bootstrap CI: `[+2.93%, +9.89%]` |

---

## Available Model Variants & Sizes

Within this single repository ([`DuckerMaster/DuckerOCR-Thai-Restore`](https://huggingface.co/DuckerMaster/DuckerOCR-Thai-Restore)), two standard model variants are provided:

| Model Variant | Checkpoint / Format | Footprint | Recommended Deployment | Characteristics |
| :--- | :--- | :---: | :--- | :--- |
| **`DuckerOCR-Thai-Restore-Base`** | PyTorch fp32 (`models/stage4_full_checkpoint/`) | **1,140.9 MB** | GPU servers, high-throughput cloud batch processing | Full precision 32-bit floats, unquantized weights, ideal for downstream fine-tuning. |
| **`DuckerOCR-Thai-Restore-INT8`** | CTranslate2 INT8 (`models/stage4_byt5_ct2_int8/`) | **286.1 MB** | Commodity CPUs, edge devices, Docker microservices | -74.9% compressed footprint, **2.81x faster inference** on CPU, 98.0% output parity. |

---

## Training Details & Methodology

* **Base Model:** [`google/byt5-small`](https://huggingface.co/google/byt5-small) (300M parameters, byte-level character architecture).
* **Training Dataset:** [`DuckerMaster/Thai-OCR-Error`](https://huggingface.co/datasets/DuckerMaster/Thai-OCR-Error) (3,400 authentic line pairs with 25% Clean Identity regularisation).
* **Hardware & Compute:** Single NVIDIA GeForce RTX 3060 (12 GB VRAM), gradient checkpointing enabled, float32 precision.
* **Empirical Learning Curve (Stage 4):**
  * Scale 25% (850 pairs): Cross-Entropy Loss `1.6836` | Validation CER `67.98%`
  * Scale 50% (1,700 pairs): Cross-Entropy Loss `0.5331` | Validation CER `28.29%`
  * Scale 100% (3,400 pairs): Cross-Entropy Loss `0.1373` | Validation CER `22.10%`
* **Quantization (Stage 6):** Converted to **CTranslate2 INT8** with dynamic range quantization, yielding **286.1 MB** disk footprint and a **2.81x speedup** on single-thread CPU inference.

---

## Attribution & Acknowledgments

This model and its benchmark methodology build upon foundational open-source resources and research from the Thai AI community:

* **ThaiOCRBench by SCB 10X / Typhoon AI:**
  The training data and evaluation benchmarks are derived from [typhoon-ai/ThaiOCRBench](https://huggingface.co/datasets/typhoon-ai/ThaiOCRBench) developed and released by **SCB 10X Co., Ltd.** under the [CC-BY-SA-4.0](https://creativecommons.org/licenses/by-sa/4.0/) license. We gratefully acknowledge the SCB 10X / Typhoon AI team for pioneering open evaluation benchmarks and advancing the state of Thai Document AI.
* **ByT5 Architecture by Google Research:**
  The base neural network leverages the byte-level seq2seq architecture introduced in *ByT5: Towards a Token-Free Future with Pre-trained Byte-to-Byte Models* (Xue et al., Google Research, 2022).
* **OpenThai2.0-OCR-Text by iApp Technology:**
  Pretrained OCR engine weights used during baseline extraction provided under open licensing by iApp Technology Co., Ltd.

### Citation

```bibtex
@misc{duckerocr_thai_restore_2026,
  author = {DuckerMaster},
  title = {DuckerOCR-Thai-Restore: Enterprise Thai OCR Error Restorer},
  year = {2026},
  publisher = {Hugging Face},
  howpublished = {\url{https://huggingface.co/DuckerMaster/DuckerOCR-Thai-Restore}}
}

@article{thaiocrbench2024,
  title = {ThaiOCRBench: A Comprehensive Benchmark for Thai Optical Character Recognition},
  author = {SCB 10X and Typhoon AI Team},
  year = {2024},
  journal = {arXiv preprint},
  publisher = {SCB 10X Co., Ltd.}
}
```

---

## License
Released under the **[Apache 2.0 License](LICENSE)**.
