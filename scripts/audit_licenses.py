from huggingface_hub import HfApi
import json

api = HfApi()

datasets = [
    'typhoon-ai/ThaiOCRBench',
    'pepder/thai-ocr-text-images',
    'openthaigpt/thai-ocr-evaluation'
]

results = {}
for d in datasets:
    try:
        info = api.dataset_info(d)
        card_data = getattr(info, 'card_data', {})
        license_str = getattr(card_data, 'license', None) if card_data else None
        if not license_str and hasattr(info, 'tags'):
            license_tags = [t for t in info.tags if t.startswith('license:')]
            license_str = license_tags[0] if license_tags else 'Not specified in tags'
        
        results[d] = {
            "id": info.id,
            "license": license_str,
            "private": info.private,
            "downloads": getattr(info, 'downloads', 0),
            "tags": [t for t in info.tags if not t.startswith('region:')] if hasattr(info, 'tags') else [],
        }
        print(f"Dataset: {d}")
        print(f"  License: {license_str}")
        print(f"  Tags: {results[d]['tags']}")
    except Exception as e:
        results[d] = {"error": str(e)}
        print(f"Dataset: {d} -> Error: {e}")

with open("Thai-OCR-Error-Restorer/data/license_audit_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
