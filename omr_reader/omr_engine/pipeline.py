"""Función pura `read_sheet` reutilizable tanto en CLI local como en backend web."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Union

import numpy as np

from .bubbles import read_bubbles_and_grade
from .debug_overlay import render_debug_overlay, render_failure_overlay
from .fiducials import detect_and_warp
from .manifest import load_answer_key, load_manifest
from .models import OMRConfig, SheetReadResult
from .quality import assess_image_quality, assess_roi_sharpness, load_image


def read_sheet(
    image: Union[np.ndarray, str, Path],
    manifest: Union[dict[str, Any], str, Path],
    answer_key: Optional[Union[dict[str, Any], str, Path]] = None,
    config: Optional[OMRConfig] = None,
    return_debug_image: bool = False,
) -> SheetReadResult:
    """Lee y valida una hoja de respuestas OMR sin efectos secundarios en disco.

    Args:
        image: Matriz BGR de OpenCV o ruta a la imagen capturada.
        manifest: Diccionario o ruta a `layout_manifest.json`.
        answer_key: Diccionario o ruta opcional a clave externa de respuestas.
        config: Parámetros calibrables de `OMRConfig`.
        return_debug_image: Si es True, incluye `debug_image` (1500x2000 px si es válida).
    """
    cfg = config or OMRConfig()
    manifest_data = load_manifest(manifest)
    parsed_key = load_answer_key(answer_key)

    canvas_w = int(manifest_data["canvas_normalizado"]["width"])
    canvas_h = int(manifest_data["canvas_normalizado"]["height"])
    total_preguntas = len(manifest_data["preguntas"])

    base_meta: dict[str, Any] = {
        "examen": manifest_data.get("metadatos", {}),
        "canvas_normalizado": {"width": canvas_w, "height": canvas_h},
        "radio_burbuja_px": manifest_data["radio_burbuja_px"],
        "qr_requerido": False,
        "procesado_en": datetime.now(timezone.utc).isoformat(),
    }

    img, load_err = load_image(image)
    if img is None:
        return SheetReadResult(
            valida=False,
            motivo=load_err or "imagen_ilegible",
            detalle="No fue posible cargar una imagen válida para lectura OMR.",
            metadatos=base_meta,
            fiduciales=None,
            total_preguntas=total_preguntas,
        )

    ok_quality, q_motivo, q_detalle, q_diag = assess_image_quality(img, cfg)
    base_meta["calidad_imagen"] = q_diag
    if not ok_quality:
        invalid_res = SheetReadResult(
            valida=False,
            motivo=q_motivo,
            detalle=q_detalle,
            metadatos=base_meta,
            fiduciales=None,
            total_preguntas=total_preguntas,
        )
        if return_debug_image:
            invalid_res.debug_image = render_failure_overlay(img, invalid_res, [])
        return invalid_res

    geom_fid = manifest_data.get("geometria_fiduciales", {})
    fid_res = detect_and_warp(
        img,
        canvas_w,
        canvas_h,
        cfg,
        expected_roi_aspect=geom_fid.get("expected_roi_aspect"),
        ideal_marker_to_quad_ratio=geom_fid.get("ideal_marker_to_quad_ratio"),
    )
    if not fid_res.ok or fid_res.warped_image is None:
        invalid_res = SheetReadResult(
            valida=False,
            motivo=fid_res.motivo or "marcadores_no_detectados",
            detalle=fid_res.detalle,
            metadatos=base_meta,
            fiduciales=None,
            total_preguntas=total_preguntas,
        )
        if return_debug_image:
            invalid_res.debug_image = render_failure_overlay(
                img, invalid_res, fid_res.candidates_debug
            )
        return invalid_res

    fiduciales_dict = {
        cid: info.to_dict() for cid, info in fid_res.corners.items()
    }

    ok_roi, roi_motivo, roi_detalle, roi_diag = assess_roi_sharpness(
        fid_res.warped_image, cfg
    )
    base_meta["calidad_roi"] = roi_diag
    if not ok_roi:
        invalid_res = SheetReadResult(
            valida=False,
            motivo=roi_motivo or "imagen_borrosa",
            detalle=roi_detalle,
            metadatos=base_meta,
            fiduciales=fiduciales_dict,
            total_preguntas=total_preguntas,
            respuestas=[],
            calificacion=None,
        )
        if return_debug_image:
            invalid_res.debug_image = render_failure_overlay(
                fid_res.warped_image, invalid_res, []
            )
        return invalid_res

    readings, calificacion, empty_baseline, grid_validation = read_bubbles_and_grade(
        fid_res.warped_image, manifest_data, parsed_key, cfg
    )
    grid_ok, grid_motivo, grid_detalle, grid_diag = grid_validation

    base_meta["rotacion_grados"] = fid_res.rotation_deg
    base_meta["orientacion_cuadrante_grados"] = fid_res.orientation_quadrant_deg
    base_meta["linea_base_vacia"] = empty_baseline
    base_meta["validacion_cuadricula"] = grid_diag

    if not grid_ok:
        invalid_res = SheetReadResult(
            valida=False,
            motivo=grid_motivo or "cuadricula_desalineada",
            detalle=grid_detalle,
            metadatos=base_meta,
            fiduciales=fiduciales_dict,
            total_preguntas=total_preguntas,
            respuestas=[],
            calificacion=None,
        )
        if return_debug_image:
            invalid_res.debug_image = render_failure_overlay(
                fid_res.warped_image, invalid_res, []
            )
        return invalid_res

    result = SheetReadResult(
        valida=True,
        motivo=None,
        detalle=None,
        metadatos=base_meta,
        fiduciales=fiduciales_dict,
        total_preguntas=len(readings),
        respuestas=readings,
        calificacion=calificacion,
    )

    if return_debug_image:
        result.debug_image = render_debug_overlay(
            fid_res.warped_image, result, manifest_data, cfg
        )

    return result
