"""
Unit tests for unified DuckerOCRPipeline (src/pipeline.py)
"""

import pytest
from src.pipeline import DuckerOCRPipeline, RestorationTrace, EvaluationPairResult


@pytest.fixture
def pipeline():
    return DuckerOCRPipeline()


def test_pipeline_empty_and_numbers(pipeline):
    # Empty string bypass
    trace_empty = pipeline.restore_line("")
    assert trace_empty.final_output == ""
    assert "EMPTY_BYPASS" in trace_empty.applied_stages

    # Pure number bypass
    trace_num = pipeline.restore_line("123,456.78")
    assert trace_num.final_output == "123,456.78"
    assert "PURE_NUM_BYPASS" in trace_num.applied_stages


def test_pipeline_stage1_and_stage1_5(pipeline):
    # Stage 1: Double sara e -> sara ae (เ + เ -> แ)
    text1 = "เเละการเงิน"
    trace1 = pipeline.restore_line(text1)
    assert "และ" in trace1.final_output
    assert "STAGE_1_CANONICAL" in trace1.applied_stages

    # Stage 1.5: High precision dictionary confusion (ดวามปลอดภัย -> ความปลอดภัย)
    text2 = "เพื่อดวามปลอดภัย"
    trace2 = pipeline.restore_line(text2)
    assert "ความปลอดภัย" in trace2.final_output
    assert "STAGE_1_5_CONFUSION" in trace2.applied_stages


def test_pipeline_ablation_toggles():
    # Pipeline without Stage 1.5
    pipe_no_s1_5 = DuckerOCRPipeline(enable_stage1_5=False)
    trace = pipe_no_s1_5.restore_line("เเละการเงิน")
    assert "STAGE_1_5_CONFUSION" not in trace.applied_stages

    # Pipeline without Guard
    pipe_no_guard = DuckerOCRPipeline(enable_guard=False)
    trace_g = pipe_no_guard.restore_line("ข้อความทดสอบ")
    assert trace_g.guard_status == "BYPASSED"


def test_pipeline_evaluate_pair(pipeline):
    raw_ocr = "เเละ o.o5 บาท"
    gt = "และ 0.05 บาท"
    eval_res = pipeline.evaluate_pair(raw_ocr, gt)

    assert isinstance(eval_res, EvaluationPairResult)
    assert eval_res.restored_ocr == "และ 0.05 บาท"
    assert eval_res.restored_cer == 0.0
    assert eval_res.relative_cer_reduction == 100.0
    assert eval_res.is_overcorrected is False
    assert eval_res.dpr_preserved is True


def test_pipeline_document_restoration(pipeline):
    doc = "เเละข้อที่ 1\no.o5 บาท\n1,OOO ชิ้u"
    restored = pipeline.restore_document(doc)
    lines = restored.split("\n")
    assert len(lines) == 3
    assert "และข้อที่ 1" in lines[0]
    assert "0.05 บาท" in lines[1]
