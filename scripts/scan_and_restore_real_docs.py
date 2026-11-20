import os
import sys
from pathlib import Path
import easyocr
from PIL import Image

# Setup paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import ctranslate2
from transformers import AutoTokenizer
from stage1_normalizer import Stage1Normalizer
from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
from risk_router import RiskProxyRouter
from semantic_guard import SemanticGuard
from eval_metrics import compute_cer, compute_dpr

def main():
    print("=" * 70)
    print("DuckerOCR Authentic Document Live Scan & Restoration Benchmark")
    print("=" * 70)

    # 1. Initialize EasyOCR
    model_dir = PROJECT_ROOT / "models" / "easyocr"
    user_net_dir = model_dir / "user_network"
    user_net_dir.mkdir(parents=True, exist_ok=True)
    
    print("[1/3] Initializing EasyOCR (GPU accelerated)...")
    reader = easyocr.Reader(['th', 'en'], 
                            model_storage_directory=str(model_dir), 
                            user_network_directory=str(user_net_dir),
                            gpu=True)
    print("      EasyOCR ready.")

    # 2. Initialize DuckerOCR
    print("[2/3] Initializing DuckerOCR Pipeline (ByT5 INT8 + Guards)...")
    byt5_dir = PROJECT_ROOT / "models" / "byt5_thai_ocr_ct2_int8"
    translator = ctranslate2.Translator(str(byt5_dir), device="cpu", compute_type="int8")
    tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")
    stage1 = Stage1Normalizer()
    stage1_5 = Stage1_5ConfusionNormalizer()
    router = RiskProxyRouter()
    guard = SemanticGuard(mode="balanced")
    print("      DuckerOCR ready.")

    def restore_text(raw_text: str) -> tuple:
        if not raw_text.strip():
            return raw_text, "ZONE_1", "EMPTY"
        
        # Check pure digits
        clean_num = raw_text.replace(",", "").replace(".", "").replace("-", "").replace("/", "").strip()
        if clean_num.isdigit():
            return raw_text, "ZONE_1", "PURE_NUM_BYPASS"

        # Stage 1: Unicode Normalization
        s1 = stage1.normalize_unicode(raw_text)

        # Stage 1.5: High-Precision Contextual Confusion Normalizer
        s1_5_res = stage1_5.normalize(s1)
        current_text = s1_5_res.normalized_text

        # Risk Router
        assessment = router.compute_risk_score(current_text)

        if assessment.zone == "ZONE_1":
            action_tag = "STAGE1_5_CONFUSION" if s1_5_res.changes else "STAGE1_CLEAN"
            return current_text, "ZONE_1", action_tag

        tokens = tokenizer.tokenize(current_text) + ["</s>"]
        trans = translator.translate_batch([tokens], max_decoding_length=512, beam_size=2)
        hyp = trans[0].hypotheses[0]
        token_ids = tokenizer.convert_tokens_to_ids(hyp)
        pred_neural = tokenizer.decode(token_ids, skip_special_tokens=True)

        guard_res = guard.validate(current_text, pred_neural)
        return guard_res.final_text, assessment.zone, guard_res.action

    # 3. Test Cases: 3 Authentic Real Documents
    docs = [
        {
            "id": "DOC-1 (Thermal Receipt)",
            "name": "Hungry Nerd Restaurant Thermal Receipt (B716DED2)",
            "file": PROJECT_ROOT / "docs" / "demo_samples" / "real_receipt_B716DED2.jpg",
            "type": "Retail & Food (Thermal Print, Loopless Font, Numbers/Prices)",
            "max_lines": 15
        },
        {
            "id": "DOC-2 (Financial Table)",
            "name": "Corporate Balance Sheet Statement (9A3FD3D7)",
            "file": PROJECT_ROOT / "docs" / "demo_samples" / "sample6_table_9A3FD3D7.jpg",
            "type": "Finance & Accounting (Multi-column Table, Decimals, Asset Lines)",
            "max_lines": 15
        },
        {
            "id": "DOC-3 (Government Notice)",
            "name": "Bangkok Metropolitan Administration Public Notice (1246E9A0)",
            "file": PROJECT_ROOT / "docs" / "demo_samples" / "real_gov_1246E9A0.jpg",
            "type": "Government & Legal (Formal Thai, TH Sarabun Font, Long-form text)",
            "max_lines": 15
        }
    ]

    print("\n[3/3] Scanning and Restoring Authentic Documents...")
    
    for doc in docs:
        print("\n" + "=" * 70)
        print(f"DOCUMENT: {doc['id']} - {doc['name']}")
        print(f"Category: {doc['type']}")
        img = Image.open(doc['file'])
        print(f"File Path: {doc['file'].name} | Dimensions: {img.size[0]}x{img.size[1]} | Mode: {img.mode}")
        print("-" * 70)

        # Scan with EasyOCR
        # If image is very large, downscale slightly for fast CRAFT bounding box
        scan_target = str(doc['file'])
        if img.size[1] > 2000:
            scale = 1600 / img.size[1]
            resized_path = PROJECT_ROOT / "docs" / "demo_samples" / f"temp_{doc['file'].name}"
            img.resize((int(img.size[0] * scale), 1600)).save(resized_path)
            scan_target = str(resized_path)

        ocr_results = reader.readtext(scan_target, detail=0)
        
        # Clean up temp if created
        if scan_target != str(doc['file']) and os.path.exists(scan_target):
            try:
                os.remove(scan_target)
            except Exception:
                pass

        print(f"Total Lines Detected by EasyOCR: {len(ocr_results)}")
        sample_lines = ocr_results[:doc['max_lines']]

        print(f"\n--- Line-by-Line Restoration Sample (First {len(sample_lines)} lines) ---")
        for idx, line in enumerate(sample_lines, 1):
            restored, zone, decision = restore_text(line)
            diff_mark = " [FIXED]" if line != restored else " [PRESERVED]"
            print(f"#{idx:02d} | RAW      : {line}")
            print(f"    | RESTORED : {restored}{diff_mark}")
            print(f"    | Route    : {zone} | Action: {decision}")
            print("-" * 50)

if __name__ == "__main__":
    main()
