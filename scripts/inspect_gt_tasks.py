import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
data = json.load(open(PROJECT_ROOT / "docs/real_benchmark_20/benchmark_samples.json", encoding="utf-8"))

for i, d in enumerate(data):
    gt = d["ground_truth"]
    has_json = any(line.strip().startswith('"') and (":" in line or "{" in line) for line in gt.splitlines())
    print(f"Doc {i:02d} | {d['domain']:<16} | {d['id']} | Task: {d['task']:<28} | JSON: {has_json} | Lines: {len(gt.splitlines())}")
    if has_json:
        for l in gt.splitlines()[:3]:
            print(f"      GT: {l[:70]}")
