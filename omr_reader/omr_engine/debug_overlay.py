"""Generación visual de `debug_overlay.png` para calibración y diagnóstico."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from .models import OMRConfig, SheetReadResult


def _draw_pill_label(
    img: np.ndarray,
    text: str,
    org: tuple[int, int],
    bg_color: tuple[int, int, int],
    text_color: tuple[int, int, int] = (255, 255, 255),
    font_scale: float = 0.52,
    thickness: int = 1,
) -> None:
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), baseline = cv2.getTextSize(text, font, font_scale, thickness)
    x, y = org
    pad_x, pad_y = 6, 4
    h, w = img.shape[:2]
    x = max(2, min(x, w - tw - 2 * pad_x - 2))
    y = max(th + pad_y + 2, min(y, h - baseline - pad_y - 2))
    cv2.rectangle(
        img,
        (x, y - th - pad_y),
        (x + tw + 2 * pad_x, y + baseline + pad_y),
        bg_color,
        -1,
    )
    cv2.putText(img, text, (x + pad_x, y), font, font_scale, text_color, thickness, cv2.LINE_AA)


def render_debug_overlay(
    warped_bgr: np.ndarray,
    result: SheetReadResult,
    manifest: dict[str, Any],
    config: OMRConfig,
) -> np.ndarray:
    """Dibuja sobre el lienzo 1500x2000 px las 4 esquinas, círculos de muestreo y lectura."""
    overlay = warped_bgr.copy()
    h, w = overlay.shape[:2]

    # 1) Etiquetar las 4 esquinas (TL hueco, TR, BR, BL) dentro del lienzo normalizado
    corners_spec = [
        ("TL (HUECO)", (0, 0), (14, 28), (180, 90, 0)),
        ("TR", (w - 1, 0), (w - 60, 28), (20, 120, 20)),
        ("BR", (w - 1, h - 1), (w - 60, h - 14), (20, 120, 20)),
        ("BL", (0, h - 1), (14, h - 14), (20, 120, 20)),
    ]
    for label, pt, label_pos, color in corners_spec:
        cx, cy = pt
        cv2.circle(overlay, (cx, cy), 14, color, 3, cv2.LINE_AA)
        cv2.line(overlay, (max(0, cx - 22), cy), (min(w - 1, cx + 22), cy), color, 2)
        cv2.line(overlay, (cx, max(0, cy - 22)), (cx, min(h - 1, cy + 22)), color, 2)
        _draw_pill_label(overlay, label, label_pos, color, font_scale=0.58, thickness=2)

    # 2) Dibujar cada pregunta evaluada, sus burbujas y lectura asignada
    radius_px = float(manifest["radio_burbuja_px"])
    xy_px = manifest.get("radio_burbuja_xy_px") or {}
    rx_px = float(xy_px.get("rx", radius_px))
    ry_px = float(xy_px.get("ry", radius_px))
    inner_rx = max(3, int(round(rx_px * config.inner_radius_factor)))
    inner_ry = max(3, int(round(ry_px * config.inner_radius_factor)))
    outer_rx = max(4, int(round(rx_px)))
    outer_ry = max(4, int(round(ry_px)))
    outer_r = max(outer_rx, outer_ry)

    q_coords_map = {
        int(q["numero"]): q["coordenadas_normalizadas"] for q in manifest["preguntas"]
    }

    for reading in result.respuestas:
        coords = q_coords_map.get(reading.numero, {})
        dx, dy = reading.offset_px if len(reading.offset_px) == 2 else (0.0, 0.0)
        detected_set = set(reading.respuesta_detectada or [])
        expected_set = set(reading.respuestas_correctas or [])
        last_x = 0
        last_y = 0

        for opt in reading.opciones_disponibles:
            if opt not in coords:
                continue
            cx_f, cy_f = coords[opt]
            cx, cy = int(round(cx_f + dx)), int(round(cy_f + dy))
            last_x, last_y = cx, cy
            is_marked = opt in detected_set
            is_expected = opt in expected_set

            # Contorno nominal de burbuja
            cv2.ellipse(overlay, (cx, cy), (outer_rx, outer_ry), 0, 0, 360, (145, 145, 145), 1, cv2.LINE_AA)

            if is_marked:
                if reading.estado == "incorrecta" and not is_expected:
                    color = (0, 0, 220)  # Rojo: marca incorrecta
                elif reading.confianza == "baja":
                    color = (0, 140, 255)  # Naranja: marca dudosa
                else:
                    color = (0, 175, 0)  # Verde: marcada
                cv2.ellipse(overlay, (cx, cy), (inner_rx, inner_ry), 0, 0, 360, color, 2, cv2.LINE_AA)
            else:
                if is_expected:
                    # Amarillo/cian para mostrar clave esperada que no fue marcada
                    cv2.ellipse(overlay, (cx, cy), (inner_rx, inner_ry), 0, 0, 360, (0, 200, 230), 2, cv2.LINE_AA)
                else:
                    cv2.ellipse(overlay, (cx, cy), (inner_rx, inner_ry), 0, 0, 360, (190, 130, 70), 1, cv2.LINE_AA)

            score_val = reading.puntajes_burbujas.get(opt, 0.0)
            score_txt = f"{score_val:.2f}".lstrip("0")
            cv2.putText(
                overlay,
                score_txt,
                (cx - 12, cy + outer_r + 11),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.33,
                (70, 70, 70),
                1,
                cv2.LINE_AA,
            )

        if reading.opciones_disponibles:
            ans_str = (
                ",".join(reading.respuesta_detectada)
                if reading.respuesta_detectada
                else "NULL"
            )
            if reading.estado == "correcta":
                tag = f"-> {ans_str} [OK]"
                tag_color = (0, 145, 0)
            elif reading.estado == "incorrecta":
                exp_str = ",".join(reading.respuestas_correctas or [])
                tag = f"-> {ans_str} [X:{exp_str}]"
                tag_color = (0, 0, 205)
            elif reading.estado == "sin_responder":
                exp_str = ",".join(reading.respuestas_correctas or [])
                tag = f"-> NULL [:{exp_str}]"
                tag_color = (0, 120, 210)
            else:
                tag = f"-> {ans_str}"
                tag_color = (60, 60, 60) if reading.respuesta_detectada else (130, 130, 130)

            cv2.putText(
                overlay,
                tag,
                (last_x + outer_r + 8, last_y + 4),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                tag_color,
                1,
                cv2.LINE_AA,
            )

    # 3) Barra de estado superior compacta
    cal_txt = ""
    if result.calificacion is not None:
        c = result.calificacion
        cal_txt = f" | Nota: {c.nota_sobre_10:.2f}/10 ({c.correctas}/{c.preguntas_con_clave})"
    rot = result.metadatos.get("rotacion_grados", 0.0)
    base = result.metadatos.get("linea_base_vacia", 0.0)
    banner = (
        f"VALIDA | Preguntas: {result.total_preguntas} | "
        f"Rot: {rot:.1f} deg | Base vacia: {base:.2f}{cal_txt}"
    )
    _draw_pill_label(overlay, banner, (165, 28), (35, 35, 35), font_scale=0.55, thickness=1)

    return overlay


def render_failure_overlay(
    original_bgr: np.ndarray,
    result: SheetReadResult,
    candidates_debug: list[dict[str, Any]],
) -> np.ndarray:
    """Genera una imagen diagnóstica sobre la foto original cuando falla la validación."""
    overlay = original_bgr.copy()
    for cand in candidates_debug:
        bx, by, bw, bh = cand["bbox"]
        cv2.rectangle(overlay, (bx, by), (bx + bw, by + bh), (0, 165, 255), 2)
        cx, cy = int(round(cand["center"][0])), int(round(cand["center"][1]))
        cv2.circle(overlay, (cx, cy), 6, (0, 0, 255), -1)

    motivo = result.motivo or "error_desconocido"
    banner = f"VALIDA: FALSE | MOTIVO: {motivo}"
    _draw_pill_label(overlay, banner, (20, 42), (0, 0, 190), font_scale=0.75, thickness=2)
    return overlay
