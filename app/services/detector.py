"""Stage 1: AI-text detection service built on desklib/ai-text-detector-v1.01 (MIT).

Preserves the torch.jit.script compatibility shim for newer PyTorch builds where
torch.jit.script was removed while transformers' DeBERTa-v2 modeling file still
uses it as a decorator.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, Dict, List, Optional

from app.config import settings

logger = logging.getLogger("aiic.detector")


class DetectorUnavailableError(RuntimeError):
    """Raised when the detector model cannot run (never invent a fallback score)."""


class DesklibDetectorService:
    def __init__(
        self,
        model_name: str = settings.ai_detector_model,
        min_words: int = settings.ai_min_words,
        flag_threshold: float = settings.ai_flag_threshold,
        max_tokens: int = settings.ai_max_tokens,
        stride: int = settings.ai_token_stride,
    ) -> None:
        self.model_name = model_name
        self.min_words = min_words
        self.flag_threshold = flag_threshold
        self.max_tokens = max_tokens
        self.stride = stride

        self.tokenizer = None
        self.model = None
        self.torch_module = None
        self.onnx_session = None
        self.onnx_tokenizer = None
        self.model_error: Optional[str] = None
        self._scorer_override: Optional[Callable[[str], float]] = None

    @property
    def is_loaded(self) -> bool:
        return self._scorer_override is not None or self.onnx_session is not None or (
            self.model is not None and self.tokenizer is not None and self.torch_module is not None
        )

    def load_model(self) -> None:
        """Load desklib/ai-text-detector-v1.01 unless AI_DETECTOR_SKIP_LOAD=1."""
        if settings.ai_detector_skip_load:
            self.model_error = "Model loading skipped via AI_DETECTOR_SKIP_LOAD=1"
            logger.warning(self.model_error)
            return

        if settings.ai_detector_backend == "onnx":
            self._load_onnx()
            return

        try:
            import torch
            from torch import nn

            # Compatibility shim for PyTorch builds where torch.jit.script was removed
            # while transformers' DeBERTa-v2 modeling file still decorates helpers with it.
            if not hasattr(torch.jit, "script"):
                torch.jit.script = lambda fn=None, *a, **kw: fn if fn is not None else (lambda f: f)

            from transformers import AutoConfig, AutoModel, AutoTokenizer, PreTrainedModel

            class DesklibAIDetectionModel(PreTrainedModel):
                config_class = AutoConfig

                def __init__(self, config):
                    super().__init__(config)
                    self.model = AutoModel.from_config(config)
                    self.classifier = nn.Linear(config.hidden_size, 1)
                    self.post_init()

                def forward(self, input_ids, attention_mask=None):
                    hidden = self.model(input_ids, attention_mask=attention_mask)[0]
                    mask = attention_mask.unsqueeze(-1).float()
                    pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
                    return self.classifier(pooled)

            logger.info("Loading AI detector model: %s", self.model_name)
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = DesklibAIDetectionModel.from_pretrained(self.model_name).eval()
            self.torch_module = torch
            self.model_error = None
            logger.info("AI detector model loaded successfully.")
        except Exception as exc:  # pragma: no cover - depends on local ML env
            self.tokenizer = None
            self.model = None
            self.torch_module = None
            self.model_error = str(exc)
            logger.warning(
                "AI detector model could not be loaded (%s). Applications will remain pending_ai_check.",
                self.model_error,
            )

    def _load_onnx(self) -> None:
        """Load the pinned, compact CPU detector downloaded during build."""
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer
            root = Path(__file__).resolve().parents[2] / "detector_model"
            tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
            tokenizer.enable_truncation(max_length=256, stride=32)
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 1
            opts.inter_op_num_threads = 1
            opts.enable_cpu_mem_arena = False
            opts.enable_mem_pattern = False
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
            session = ort.InferenceSession(str(root / "model_int8.onnx"), sess_options=opts,
                                           providers=["CPUExecutionProvider"])
            self.onnx_tokenizer = tokenizer
            self.onnx_session = session
            self.model_error = None
            logger.info("Compact ONNX AI detector loaded")
        except Exception as exc:
            self.onnx_session = None
            self.onnx_tokenizer = None
            self.model_error = f"ONNX detector unavailable ({type(exc).__name__})"
            logger.warning(self.model_error)

    def _score_onnx(self, text: str) -> float:
        import numpy as np
        try:
            encoded = self.onnx_tokenizer.encode(text)
            weighted_sum = 0.0
            token_count = 0
            for enc in [encoded, *encoded.overflowing]:
                inputs = {
                    "input_ids": np.asarray([enc.ids], dtype=np.int64),
                    "attention_mask": np.asarray([enc.attention_mask], dtype=np.int64),
                }
                logits = self.onnx_session.run(["logits"], inputs)[0][0]
                probs = np.exp(logits - np.max(logits))
                score = float(probs[1] / probs.sum())
                if not np.isfinite(score):
                    raise ValueError("Non-finite classifier result")
                weight = sum(enc.attention_mask)
                weighted_sum += score * weight
                token_count += weight
            return weighted_sum / max(token_count, 1)
        except Exception as exc:
            raise DetectorUnavailableError("ONNX detector inference failed") from exc

    def _chunk_words(self, words: List[str], chunk_size: int = 450, overlap: int = 40) -> List[str]:
        """Split very long text into overlapping word chunks before tokenizing."""
        if len(words) <= chunk_size:
            return [" ".join(words)]
        chunks: List[str] = []
        step = max(chunk_size - overlap, 1)
        start = 0
        while start < len(words):
            piece = words[start : start + chunk_size]
            if not piece:
                break
            chunks.append(" ".join(piece))
            if start + chunk_size >= len(words):
                break
            start += step
        return chunks

    def _score_chunk_ratio(self, text: str) -> float:
        if self._scorer_override is not None:
            return float(self._scorer_override(text))

        if not self.is_loaded:
            raise DetectorUnavailableError(
                self.model_error or "AI detector model is not loaded."
            )

        if self.onnx_session is not None:
            return self._score_onnx(text)

        enc = self.tokenizer(
            text,
            truncation=True,
            max_length=self.max_tokens,
            stride=self.stride,
            return_overflowing_tokens=True,
            padding=True,
            return_tensors="pt",
        )
        with self.torch_module.no_grad():
            logits = self.model(enc["input_ids"], enc["attention_mask"])
        probs = self.torch_module.sigmoid(logits).squeeze(-1)
        if probs.ndim == 0:
            return float(probs.item())
        weights = enc["attention_mask"].sum(1).float()
        return float((probs * weights).sum() / weights.sum())

    def score_text(self, text: str, *, min_words: Optional[int] = None) -> dict:
        """Score a single section text using chunked word-weighted averaging.

        Returns ratio score in [0, 1] and percentage in [0, 100].
        """
        threshold_words = self.min_words if min_words is None else min_words
        words = (text or "").strip().split()
        word_total = len(words)
        if word_total < threshold_words:
            return {
                "verdict": "too_short",
                "words": word_total,
                "score": None,
                "score_percent": None,
                "chunks": 0,
            }

        if not self.is_loaded:
            raise DetectorUnavailableError(
                self.model_error or "AI detector model is not loaded."
            )

        chunks = self._chunk_words(words)
        weighted_sum = 0.0
        total_chunk_words = 0
        for chunk in chunks:
            c_words = len(chunk.split())
            c_score = self._score_chunk_ratio(chunk)
            c_score = max(0.0, min(1.0, c_score))
            weighted_sum += c_score * c_words
            total_chunk_words += c_words

        score_ratio = weighted_sum / max(total_chunk_words, 1)
        verdict = "review" if score_ratio >= self.flag_threshold else "not_flagged"
        return {
            "verdict": verdict,
            "words": word_total,
            "score": round(score_ratio, 4),
            "score_percent": round(score_ratio * 100, 1),
            "chunks": len(chunks),
        }

    def check_sections(self, fields: Dict[str, str]) -> dict:
        """Check configured sections separately and return max section score.

        Raises DetectorUnavailableError if the model is not available.
        """
        section_results: Dict[str, dict] = {}
        numeric_scores: List[float] = []

        for field_name, text in fields.items():
            res = self.score_text(text)
            section_results[field_name] = res
            if res["score"] is not None:
                numeric_scores.append(res["score"])

        overall = max(numeric_scores) if numeric_scores else None
        flagged = overall is not None and overall >= self.flag_threshold
        return {
            "model_name": self.model_name,
            "sections": section_results,
            "overall_score": round(overall, 4) if overall is not None else None,
            "overall_score_percent": round(overall * 100, 1) if overall is not None else None,
            "flagged": flagged,
            "threshold": self.flag_threshold,
        }


detector_service = DesklibDetectorService()
