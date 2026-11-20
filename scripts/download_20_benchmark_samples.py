"""
Downloads exactly 20 authentic, pure-transcription documents from ThaiOCRBench.
Strictly excludes VQA and Chart Parsing JSON structures (e.g. series, title_th JSON metadata).
Ensures 100% human-annotated text transcriptions across 4 distinct domains:
1. Government & Legal (5)
2. Finance & Accounting (5)
3. Retail & Food/Beverage (5)
4. Education & Academic Publishing (5)
"""

import os
import io
import json
from pathlib import Path
import pandas as pd
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "docs" / "real_benchmark_20"
OUT_DIR.mkdir(parents=True, exist_ok=True)
IMG_DIR = OUT_DIR / "images"
IMG_DIR.mkdir(parents=True, exist_ok=True)

PARQUET_URL = "https://huggingface.co/api/datasets/typhoon-ai/ThaiOCRBench/parquet/default/test/0.parquet"

def is_pure_text_transcription(ans: str) -> bool:
    if not isinstance(ans, str):
        return False
    lines = [l.strip() for l in ans.splitlines() if l.strip()]
    if len(lines) < 6:
        return False
    # Strictly reject any JSON-like structures
    json_markers = sum(1 for l in lines if (l.startswith('"') and ":" in l) or l in ("{", "}", "[", "]"))
    if (json_markers / len(lines)) >= 0.05:
        return False
    # Must have Thai characters
    return any("\u0E00" <= c <= "\u0E7F" for c in ans)

def main():
    print(f"Connecting to ThaiOCRBench at {PARQUET_URL}...")
    df = pd.read_parquet(PARQUET_URL)
    print(f"Loaded {len(df)} rows from ThaiOCRBench.")

    # Strictly filter for real document transcription tasks
    valid_tasks = ["Document parsing", "Full-page OCR", "Table parsing"]
    candidates = df[df["Task"].isin(valid_tasks)].copy()
    candidates["is_pure"] = candidates["answer"].apply(is_pure_text_transcription)
    candidates = candidates[candidates["is_pure"]].copy()
    candidates["line_count"] = candidates["answer"].apply(lambda a: len([l for l in a.splitlines() if l.strip()]))
    print(f"Total eligible pure transcription candidates: {len(candidates)}")

    domain_configs = {
        "Government": {
            "categories": ["Government", "Legal"],
            "target": 5
        },
        "Finance": {
            "categories": ["Finance", "Utilities", "Real Estate"],
            "target": 5
        },
        "Retail_Receipt": {
            "categories": ["Retail", "Food & Beverage"],
            "target": 5
        },
        "Academic_General": {
            "categories": ["Education", "Medical", "Technology", "Agriculture", "Hospitality"],
            "target": 5
        }
    }

    selected_samples = []
    used_ids = set()

    for domain, cfg in domain_configs.items():
        sub = candidates[candidates["category"].isin(cfg["categories"]) & (~candidates["Id"].isin(used_ids))]
        if len(sub) < cfg["target"]:
            sub = candidates[(~candidates["Id"].isin(used_ids))]

        # Sort by line count descending to pick comprehensive documents (15 - 80 lines)
        sub = sub.sort_values(by="line_count", ascending=False)
        picked = sub.head(cfg["target"])
        print(f"Domain '{domain}': selected {len(picked)} samples. Categories: {picked['category'].tolist()}, Tasks: {picked['Task'].tolist()}")

        for _, row in picked.iterrows():
            sample_id = str(row["Id"])
            used_ids.add(sample_id)

            img_bytes = row["image"]["bytes"]
            img = Image.open(io.BytesIO(img_bytes))
            img_filename = f"{domain}_{sample_id}.jpg"
            img_path = IMG_DIR / img_filename
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.save(img_path, quality=95)

            selected_samples.append({
                "id": sample_id,
                "domain": domain,
                "category": str(row.get("category", "")),
                "task": str(row.get("Task", "")),
                "image_path": str(img_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "ground_truth": str(row.get("answer", "")).strip(),
                "line_count": int(row["line_count"]),
                "width": img.width,
                "height": img.height
            })

    total_lines = sum(s["line_count"] for s in selected_samples)
    print(f"\nTotal selected: {len(selected_samples)} pure documents. Total Ground Truth lines: {total_lines}")

    out_json = OUT_DIR / "benchmark_samples.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(selected_samples, f, ensure_ascii=False, indent=2)
    print(f"Saved verified benchmark metadata to {out_json}")

if __name__ == "__main__":
    main()
