"""
Unit tests for Synthetic OCR Noise Generator & Identity Mapping Ratio
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from noise_generator import ThaiOCRNoiseGenerator


def test_identity_mapping_guarantee():
    gen = ThaiOCRNoiseGenerator(seed=123)
    text = "บริษัท ไทยพาณิชย์ จำกัด (มหาชน)"
    corrupted, clean = gen.generate_pair(text, is_identity=True)
    assert corrupted == clean
    assert corrupted == text


def test_noise_injection_produces_corruption():
    gen = ThaiOCRNoiseGenerator(seed=42)
    clean = "ใบกำกับภาษีเต็มรูป ยอดเงินรวม 1,500.00 บาท"
    corrupted, _ = gen.generate_pair(clean, is_identity=False, noise_bin=0.20)
    assert corrupted != clean
    assert len(corrupted) > 0


def test_batch_identity_ratio_distribution():
    gen = ThaiOCRNoiseGenerator(seed=999)
    # Generate 1,000 synthetic items
    sample_texts = ["ข้อความทดสอบสำหรับการตรวจสอบสัดส่วนไอเดนทิตี้"] * 1000
    batch = gen.create_batch(sample_texts, identity_ratio=0.25)

    identity_count = sum(1 for item in batch if item["is_identity"])
    ratio = identity_count / len(batch)

    # 25% ratio with binomial confidence interval check (~22% - 28%)
    assert 0.21 <= ratio <= 0.29, f"Identity ratio unexpected: {ratio:.3f}"


def test_loopless_confusion_presence():
    gen = ThaiOCRNoiseGenerator(seed=42)
    # Test specific characters can be substituted
    text = "นรมนก"
    corruptions = set()
    for _ in range(30):
        c = gen.inject_noise(text, cer_target=0.5)
        corruptions.add(c)

    # Should produce variations
    assert len(corruptions) > 1
