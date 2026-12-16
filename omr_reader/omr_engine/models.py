"""Modelos de datos y configuración del motor de lectura OMR."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

import numpy as np


@dataclass
class OMRConfig:
    """Parámetros calibrables para calidad de imagen, fiduciales y lectura de burbujas."""

    # Calidad y desenfoque
    min_image_dim: int = 400
    blur_edge_laplacian_threshold: float = 180.0
    blur_peak_laplacian_threshold: float = 45.0
    roi_blur_edge_laplacian_threshold: float = 200.0
    roi_blur_peak_laplacian_threshold: float = 35.0

    # Detección de fiduciales y geometría del ROI (respaldo Carta: 183.9 x 247.4 mm, fiducial 12 x 12 mm)
    min_quad_area_ratio: float = 0.12
    border_margin_px: int = 2
    hollow_min_score: float = 0.35
    solid_max_score: float = 0.25
    hollow_margin_min: float = 0.20
    expected_roi_aspect: float = 183.9 / 247.4
    expected_marker_to_quad_ratio: float = (12.0 * 12.0) / (183.9 * 247.4)
    aspect_min: float = 0.52
    aspect_max: float = 0.94

    # Muestreo y umbrales de relleno para lápiz HB / 2B bajo luz artificial y sombras
    inner_radius_factor: float = 0.68
    pixel_darkness_threshold: float = 0.15
    score_mean_weight: float = 0.55
    score_ratio_weight: float = 0.45
    abs_fill_threshold: float = 0.24
    min_above_sheet_baseline: float = 0.12
    row_contrast_min: float = 0.11
    row_delta_min: float = 0.11
    row_relative_fraction: float = 0.45
    strong_fill_threshold: float = 0.36

    # Alineación local por fila frente a curvatura / abombamiento del papel
    enable_row_alignment: bool = True
    align_search_dx_px: int = 14
    align_search_dy_px: int = 18
    align_min_response: float = 0.04
    align_origin_penalty: float = 0.00006
    align_smoothness_penalty: float = 0.00020
    align_min_improvement: float = 0.003
    align_decay_on_weak_signal: float = 0.70

    # Validación post-warp de alineación de cuadrícula
    enable_grid_validation: bool = True
    grid_min_ring_response: float = 0.12
    grid_min_aligned_row_ratio: float = 0.85
    grid_min_median_ring_response: float = 0.15
    grid_max_row_jump_px: float = 12.0
    grid_min_empty_baseline: float = 0.02


@dataclass
class FiducialCornerInfo:
    """Información detectada para una esquina fiducial."""

    id: str  # "TL" | "TR" | "BR" | "BL"
    center_px: list[float]
    area_px: float
    hollow_score: float
    clipped: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FiducialDetectionResult:
    """Resultado de la detección de los 4 marcadores, orientación y homografía."""

    ok: bool
    motivo: Optional[str] = None
    detalle: Optional[str] = None
    corners: dict[str, FiducialCornerInfo] = field(default_factory=dict)
    homography: Optional[np.ndarray] = None
    warped_image: Optional[np.ndarray] = None
    rotation_deg: float = 0.0
    orientation_quadrant_deg: int = 0
    candidates_debug: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class QuestionReading:
    """Lectura individual de una fila de pregunta."""

    numero: int
    opciones_disponibles: list[str]
    respuesta_detectada: Optional[list[str]]
    respuestas_correctas: Optional[list[str]]
    estado: str  # "correcta" | "incorrecta" | "sin_responder" | "sin_clave"
    puntajes_burbujas: dict[str, float]
    detalles_burbujas: dict[str, dict[str, float]]
    confianza: str  # "alta" | "media" | "baja"
    offset_px: list[float] = field(default_factory=lambda: [0.0, 0.0])

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GradingSummary:
    """Resumen de calificación cuando existe clave de respuestas."""

    clave_fuente: str  # "externa" | "manifest"
    total_preguntas: int
    preguntas_con_clave: int
    correctas: int
    incorrectas: int
    sin_responder: int
    porcentaje: float
    nota_sobre_10: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SheetReadResult:
    """Resultado completo devuelto por `read_sheet` y serializado a JSON/TXT."""

    valida: bool
    motivo: Optional[str]
    detalle: Optional[str]
    metadatos: dict[str, Any]
    fiduciales: Optional[dict[str, Any]]
    total_preguntas: int
    respuestas: list[QuestionReading] = field(default_factory=list)
    calificacion: Optional[GradingSummary] = None
    debug_image: Optional[np.ndarray] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        """Serializa el resultado a diccionario JSON-compatible (sin la matriz debug_image)."""
        return {
            "valida": self.valida,
            "motivo": self.motivo,
            "detalle": self.detalle,
            "metadatos": self.metadatos,
            "fiduciales": self.fiduciales,
            "total_preguntas": self.total_preguntas,
            "respuestas": [r.to_dict() for r in self.respuestas],
            "calificacion": self.calificacion.to_dict() if self.calificacion else None,
        }
