"""Motor local de lectura OMR para hojas de respuestas Carta impresas en láser."""

from __future__ import annotations

from .models import (
    FiducialCornerInfo,
    FiducialDetectionResult,
    GradingSummary,
    OMRConfig,
    QuestionReading,
    SheetReadResult,
)
from .pipeline import read_sheet
from .reporting import format_simple_answers, format_text_report, save_outputs

__all__ = [
    "OMRConfig",
    "FiducialCornerInfo",
    "FiducialDetectionResult",
    "QuestionReading",
    "GradingSummary",
    "SheetReadResult",
    "read_sheet",
    "format_simple_answers",
    "format_text_report",
    "save_outputs",
]
