import pandas as pd
from pathlib import Path

PARQUET_URL = "https://huggingface.co/api/datasets/typhoon-ai/ThaiOCRBench/parquet/default/test/0.parquet"
print(f"Connecting to {PARQUET_URL}...")
df = pd.read_parquet(PARQUET_URL)

valid_tasks = ["Document parsing", "Table parsing", "Full-page OCR"]
sub = df[df["Task"].isin(valid_tasks)].copy()

def is_pure_transcription(ans: str) -> bool:
    if not isinstance(ans, str):
        return False
    lines = [l.strip() for l in ans.splitlines() if l.strip()]
    if len(lines) < 5:
        return False
    # Check if lines look like JSON
    json_markers = sum(1 for l in lines if (l.startswith('"') and ":" in l) or l in ("{", "}", "[", "]", "{", "}"))
    return (json_markers / len(lines)) < 0.05

sub["is_pure"] = sub["answer"].apply(is_pure_transcription)
pure_df = sub[sub["is_pure"]].copy()

print(f"\nTotal pure transcription candidates: {len(pure_df)}")
print("\nBy Category:\n", pure_df["category"].value_counts())
print("\nBy Task:\n", pure_df["Task"].value_counts())
