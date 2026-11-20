"""
DuckerOCR-Restore-Thai: Production Pipeline
=========================================
Unified Post-OCR Text Restoration Pipeline with full stage introspection,
ablation toggles (Gate 3), and evaluation metrics.
"""

import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

# Set default directory paths
BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

os.environ["PYTHAINLP_DATA_DIR"] = str(BASE_DIR / "models" / "pythainlp_data")

from stage1_normalizer import Stage1Normalizer
from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
from risk_router import RiskProxyRouter, RiskAssessment
from semantic_guard import SemanticGuard, GuardResult
from eval_metrics import compute_cer, compute_dpr, compute_overcorrection_rate


@dataclass
class RestorationTrace:
    """Detailed trace of intermediate representations through each pipeline stage."""
    raw_input: str
    stage1_output: str
    stage1_5_output: str
    router_zone: str
    router_risk_score: float
    model_raw_output: Optional[str]
    guard_status: str  # ACCEPTED, REVERTED, BYPASSED
    final_output: str
    latency_ms: float
    applied_stages: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationPairResult:
    """Evaluation result comparing raw OCR, restored OCR, and Ground Truth."""
    raw_ocr: str
    restored_ocr: str
    ground_truth: str
    raw_cer: float
    restored_cer: float
    cer_delta: float
    relative_cer_reduction: float
    is_overcorrected: bool
    dpr_preserved: bool
    guard_reverted: bool
    trace: RestorationTrace


class DuckerOCRPipeline:
    """
    Unified Thai Post-OCR Restoration Pipeline.
    
    Orchestrates:
      Stage 1:   Canonical Normalizer (Unicode NFC, pythainlp normalize, whitespace, decimals)
      Stage 1.5: Contextual Confusion Matrix (เเ->แ, ข/ช, phinthu, acronyms)
      Router:    Risk-Proxy Router (ZONE_1: Clean bypass, ZONE_2/3: Neural processing)
      Neural:    ByT5-small (CTranslate2 INT8 or PyTorch HuggingFace checkpoint)
      Stage 3:   Semantic & Number Guard (Safety check & hallucination suppression)
    """

    def __init__(
        self,
        model_path: Optional[Union[str, Path]] = None,
        device: str = "cpu",
        enable_stage1: bool = True,
        enable_stage1_5: bool = True,
        enable_router: bool = True,
        enable_neural: bool = True,
        enable_guard: bool = True,
        guard_mode: str = "balanced",
    ):
        self.enable_stage1 = enable_stage1
        self.enable_stage1_5 = enable_stage1_5
        self.enable_router = enable_router
        self.enable_neural = enable_neural
        self.enable_guard = enable_guard

        # Initialize Subcomponents
        self.stage1 = Stage1Normalizer()
        self.stage1_5 = Stage1_5ConfusionNormalizer()
        self.router = RiskProxyRouter()
        self.guard = SemanticGuard(mode=guard_mode)

        # Initialize Model (Lazy / Fallback supported)
        self.device = device
        self.backend = None  # "ctranslate2", "pytorch", or None
        self.translator = None
        self.tokenizer = None
        self.pytorch_model = None

        default_model_dir = BASE_DIR / "models" / "byt5_thai_ocr_ct2_int8"
        target_model_dir = Path(model_path) if model_path else default_model_dir

        if self.enable_neural and target_model_dir.exists():
            self._load_model(target_model_dir)

    def _load_model(self, model_dir: Path):
        """Loads either CTranslate2 INT8 model or HuggingFace PyTorch model."""
        # 1. Try CTranslate2 INT8 model
        if (model_dir / "model.bin").exists():
            try:
                import ctranslate2
                from transformers import AutoTokenizer

                self.translator = ctranslate2.Translator(
                    str(model_dir), device=self.device, compute_type="int8"
                )
                self.tokenizer = AutoTokenizer.from_pretrained("google/byt5-small")
                self.backend = "ctranslate2"
                return
            except Exception as e:
                print(f"Notice: CTranslate2 load failed ({e}), falling back...")

        # 2. Try PyTorch HuggingFace model
        if (model_dir / "config.json").exists() or (model_dir / "pytorch_model.bin").exists() or (model_dir / "model.safetensors").exists():
            try:
                import torch
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

                self.tokenizer = AutoTokenizer.from_pretrained(str(model_dir))
                self.pytorch_model = AutoModelForSeq2SeqLM.from_pretrained(str(model_dir))
                self.pytorch_model.to(self.device)
                self.pytorch_model.eval()
                self.backend = "pytorch"
                return
            except Exception as e:
                print(f"Notice: PyTorch load failed ({e})")

        self.backend = None

    def restore_line(self, line: str) -> RestorationTrace:
        """
        Restores a single line of OCR text and returns full stage introspection.
        """
        t0 = time.perf_counter()
        applied_stages = []

        if not line or not line.strip():
            latency_ms = (time.perf_counter() - t0) * 1000
            return RestorationTrace(
                raw_input=line,
                stage1_output=line,
                stage1_5_output=line,
                router_zone="ZONE_1",
                router_risk_score=0.0,
                model_raw_output=None,
                guard_status="BYPASSED",
                final_output=line,
                latency_ms=latency_ms,
                applied_stages=["EMPTY_BYPASS"],
            )

        # Fast Bypass: Pure numbers / symbols
        clean_num = line.replace(",", "").replace(".", "").replace("-", "").replace("/", "").strip()
        if clean_num.isdigit():
            latency_ms = (time.perf_counter() - t0) * 1000
            return RestorationTrace(
                raw_input=line,
                stage1_output=line,
                stage1_5_output=line,
                router_zone="ZONE_1",
                router_risk_score=0.0,
                model_raw_output=None,
                guard_status="BYPASSED",
                final_output=line,
                latency_ms=latency_ms,
                applied_stages=["PURE_NUM_BYPASS"],
            )

        # -------------------------------------------------------------
        # Stage 1: Canonical Normalization
        # -------------------------------------------------------------
        current_text = line
        if self.enable_stage1:
            current_text = self.stage1.normalize_unicode(current_text)
            if current_text != line:
                applied_stages.append("STAGE_1_CANONICAL")
        s1_out = current_text

        # -------------------------------------------------------------
        # Stage 1.5: High-Precision Contextual Confusion Normalization
        # -------------------------------------------------------------
        if self.enable_stage1_5:
            s1_5_res = self.stage1_5.normalize(current_text)
            current_text = s1_5_res.normalized_text
            if s1_5_res.changes:
                applied_stages.append("STAGE_1_5_CONFUSION")
        s1_5_out = current_text

        # -------------------------------------------------------------
        # Router: Risk Assessment
        # -------------------------------------------------------------
        if self.enable_router:
            assessment = self.router.compute_risk_score(current_text)
            zone = assessment.zone
            risk_score = assessment.risk_score
        else:
            zone = "ZONE_2"  # Force neural processing
            risk_score = 0.5

        # If Router flags Zone 1 (Clean text) or neural is disabled -> Bypass Neural
        if zone == "ZONE_1" or not self.enable_neural or not self.backend:
            latency_ms = (time.perf_counter() - t0) * 1000
            return RestorationTrace(
                raw_input=line,
                stage1_output=s1_out,
                stage1_5_output=s1_5_out,
                router_zone=zone,
                router_risk_score=risk_score,
                model_raw_output=None,
                guard_status="BYPASSED",
                final_output=current_text,
                latency_ms=latency_ms,
                applied_stages=applied_stages,
            )

        # -------------------------------------------------------------
        # Neural Corrector (ByT5-small)
        # -------------------------------------------------------------
        applied_stages.append("NEURAL_BYT5")
        model_raw_output = self._predict_neural(current_text)

        # -------------------------------------------------------------
        # Stage 3: Semantic Guard
        # -------------------------------------------------------------
        if self.enable_guard:
            guard_res = self.guard.validate(current_text, model_raw_output)
            final_text = guard_res.final_text
            guard_status = "ACCEPTED" if guard_res.passed else "REVERTED"
            if guard_status == "REVERTED":
                applied_stages.append("GUARD_REVERTED")
            else:
                applied_stages.append("GUARD_ACCEPTED")
        else:
            final_text = model_raw_output
            guard_status = "BYPASSED"

        latency_ms = (time.perf_counter() - t0) * 1000

        return RestorationTrace(
            raw_input=line,
            stage1_output=s1_out,
            stage1_5_output=s1_5_out,
            router_zone=zone,
            router_risk_score=risk_score,
            model_raw_output=model_raw_output,
            guard_status=guard_status,
            final_output=final_text,
            latency_ms=latency_ms,
            applied_stages=applied_stages,
        )

    def _predict_neural(self, text: str) -> str:
        """Inference wrapper for CTranslate2 or PyTorch."""
        if self.backend == "ctranslate2":
            tokens = self.tokenizer.tokenize(text) + ["</s>"]
            translations = self.translator.translate_batch(
                [tokens],
                max_decoding_length=512,
                beam_size=2,
            )
            hyp = translations[0].hypotheses[0]
            token_ids = self.tokenizer.convert_tokens_to_ids(hyp)
            return self.tokenizer.decode(token_ids, skip_special_tokens=True)

        elif self.backend == "pytorch":
            import torch
            inputs = self.tokenizer(text, return_tensors="pt").to(self.device)
            with torch.no_grad():
                outputs = self.pytorch_model.generate(
                    **inputs,
                    max_length=512,
                    num_beams=2,
                    early_stopping=True,
                )
            return self.tokenizer.decode(outputs[0], skip_special_tokens=True)

        return text

    def restore_document(self, text: str) -> str:
        """Restores a multi-line document while preserving line breaks."""
        lines = text.split("\n")
        restored_lines = [self.restore_line(line).final_output for line in lines]
        return "\n".join(restored_lines)

    def evaluate_pair(self, raw_ocr: str, ground_truth: str) -> EvaluationPairResult:
        """
        Executes restoration on raw_ocr and compares both against ground_truth.
        Computes CER, Relative CER Reduction, DPR preservation, and Overcorrection.
        """
        trace = self.restore_line(raw_ocr)
        restored = trace.final_output

        raw_cer = compute_cer([raw_ocr], [ground_truth])
        restored_cer = compute_cer([restored], [ground_truth])
        cer_delta = raw_cer - restored_cer

        rel_cer_reduction = (
            ((raw_cer - restored_cer) / raw_cer * 100.0) if raw_cer > 0 else 0.0
        )

        is_clean_input = (raw_ocr == ground_truth)
        is_over = is_clean_input and (restored != raw_ocr)
        is_degraded = restored_cer > raw_cer
        dpr_ratio = compute_dpr([restored], [ground_truth])
        dpr_preserved = dpr_ratio >= 1.0

        return EvaluationPairResult(
            raw_ocr=raw_ocr,
            restored_ocr=restored,
            ground_truth=ground_truth,
            raw_cer=raw_cer,
            restored_cer=restored_cer,
            cer_delta=cer_delta,
            relative_cer_reduction=rel_cer_reduction,
            is_overcorrected=is_over,
            dpr_preserved=dpr_preserved,
            guard_reverted=(trace.guard_status == "REVERTED"),
            trace=trace,
        )
