"""Carga de imagen y evaluación de nitidez / resolución antes del pipeline OMR."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any, Optional, Union

import cv2
import numpy as np

from .models import OMRConfig


def _load_heic_via_pillow(path: Path) -> Optional[np.ndarray]:
    """Decodifica .heic/.heif de forma multiplataforma usando `pillow-heif` y `Pillow`."""
    try:
        from PIL import Image, ImageOps
        import pillow_heif
    except ImportError:
        return None

    try:
        pillow_heif.register_heif_opener()
        with Image.open(path) as pil_img:
            oriented = ImageOps.exif_transpose(pil_img)
            rgb = oriented.convert("RGB")
            rgb_arr = np.asarray(rgb)
    except Exception:
        return None

    if rgb_arr.size == 0 or int(rgb_arr.max()) == 0:
        return None
    return cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR)


def _load_heic_via_sips(path: Path) -> Optional[np.ndarray]:
    """Respaldo en macOS para .heic/.heif usando `sips`."""
    if shutil.which("sips") is None:
        return None
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_jpg = Path(tmpdir) / "converted.jpg"
        proc = subprocess.run(
            ["sips", "-s", "format", "jpeg", str(path), "--out", str(tmp_jpg)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not tmp_jpg.is_file():
            return None
        img = cv2.imread(str(tmp_jpg), cv2.IMREAD_COLOR)
        if img is None or img.size == 0 or int(img.max()) == 0:
            return None
        return img


def load_image(
    image_or_path: Union[np.ndarray, str, Path],
) -> tuple[Optional[np.ndarray], Optional[str]]:
    """Carga una imagen BGR desde ruta o ndarray, validando que no esté vacía."""
    if isinstance(image_or_path, np.ndarray):
        img = image_or_path
        if img.size == 0:
            return None, "imagen_vacia"
        if img.ndim == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        elif img.ndim == 3 and img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        elif img.ndim != 3 or img.shape[2] != 3:
            return None, "formato_imagen_invalido"
        return img.copy(), None

    path = Path(image_or_path)
    if not path.is_file():
        return None, "archivo_no_encontrado"

    if path.suffix.lower() in {".heic", ".heif"}:
        img = _load_heic_via_pillow(path)
        if img is None:
            img = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if img is None:
            img = _load_heic_via_sips(path)
        if img is None or img.size == 0 or int(img.max()) == 0:
            return None, "formato_heic_no_soportado"
        return img, None

    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        return None, "imagen_ilegible"
    return img, None


def _compute_sharpness_metrics(image: np.ndarray) -> dict[str, float]:
    """Calcula métricas de nitidez sobre escala normalizada (1200 px máximo)."""
    h, w = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    max_dim = max(h, w)
    if max_dim != 1200:
        scale = 1200.0 / float(max_dim)
        interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
        gray_norm = cv2.resize(
            gray,
            (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
            interpolation=interp,
        )
    else:
        gray_norm = gray

    lap = cv2.Laplacian(gray_norm, cv2.CV_64F)
    gx = cv2.Sobel(gray_norm, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray_norm, cv2.CV_64F, 0, 1, ksize=3)
    sobel_mag = cv2.magnitude(gx, gy)

    laplacian_var = float(lap.var())
    peak_laplacian = float(np.percentile(np.abs(lap), 99.5))

    edge_thresh = max(12.0, float(np.percentile(sobel_mag, 97.0)))
    edge_mask = sobel_mag >= edge_thresh
    if np.any(edge_mask):
        edge_laplacian_var = float(lap[edge_mask].var())
    else:
        edge_laplacian_var = laplacian_var

    return {
        "laplacian_var": round(laplacian_var, 2),
        "edge_laplacian_var": round(edge_laplacian_var, 2),
        "peak_laplacian": round(peak_laplacian, 2),
    }


def assess_image_quality(
    image: np.ndarray,
    config: OMRConfig,
) -> tuple[bool, Optional[str], Optional[str], dict[str, Any]]:
    """Verifica resolución mínima y nitidez sobre bordes impresos (resistente a fondo blanco)."""
    h, w = image.shape[:2]
    diagnostics: dict[str, Any] = {
        "width_px": int(w),
        "height_px": int(h),
    }

    if min(h, w) < config.min_image_dim:
        return (
            False,
            "resolucion_insuficiente",
            f"La imagen ({w}x{h} px) es menor al mínimo requerido ({config.min_image_dim} px).",
            diagnostics,
        )

    metrics = _compute_sharpness_metrics(image)
    diagnostics.update(metrics)

    edge_laplacian_var = metrics["edge_laplacian_var"]
    peak_laplacian = metrics["peak_laplacian"]
    if (
        edge_laplacian_var < config.blur_edge_laplacian_threshold
        or peak_laplacian < config.blur_peak_laplacian_threshold
    ):
        return (
            False,
            "imagen_borrosa",
            (
                f"Imagen demasiado borrosa (edge_laplacian_var={edge_laplacian_var:.1f}, "
                f"peak_laplacian={peak_laplacian:.1f})."
            ),
            diagnostics,
        )

    return True, None, None, diagnostics


def assess_roi_sharpness(
    warped_bgr: np.ndarray,
    config: OMRConfig,
) -> tuple[bool, Optional[str], Optional[str], dict[str, Any]]:
    """Evalúa nitidez directamente sobre el ROI aplanado (1500 x 2000) libre de fondo."""
    h, w = warped_bgr.shape[:2]
    diagnostics: dict[str, Any] = {
        "width_px": int(w),
        "height_px": int(h),
    }
    metrics = _compute_sharpness_metrics(warped_bgr)
    diagnostics.update(metrics)

    edge_laplacian_var = metrics["edge_laplacian_var"]
    peak_laplacian = metrics["peak_laplacian"]
    if (
        edge_laplacian_var < config.roi_blur_edge_laplacian_threshold
        or peak_laplacian < config.roi_blur_peak_laplacian_threshold
    ):
        return (
            False,
            "imagen_borrosa",
            (
                f"Hoja desenfocada en el ROI aplanado (edge_laplacian_var={edge_laplacian_var:.1f}, "
                f"peak_laplacian={peak_laplacian:.1f})."
            ),
            diagnostics,
        )

    return True, None, None, diagnostics
