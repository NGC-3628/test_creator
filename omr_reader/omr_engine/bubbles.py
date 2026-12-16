"""Lectura de burbujas por fila (resistente a sombras locales) y calificación."""

from __future__ import annotations

import math
from typing import Any, Optional

import cv2
import numpy as np

from .models import GradingSummary, OMRConfig, QuestionReading


def _estimate_sheet_paper_map(gray: np.ndarray, radius_px: float) -> np.ndarray:
    """Estima el mapa local de iluminación del papel preservando bordes de sombra."""
    ksize = max(31, int(round(radius_px * 2.7)) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    closed = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    smooth = cv2.GaussianBlur(closed, (0, 0), sigmaX=2.5, sigmaY=2.5)
    return smooth.astype(np.float32)


def _sample_bubble(
    gray_f: np.ndarray,
    paper_map: np.ndarray,
    cx: float,
    cy: float,
    rx_px: float,
    ry_px: float,
    config: OMRConfig,
) -> tuple[float, dict[str, float]]:
    """Mide oscuridad media, proporción rellena y referencia local de papel dentro de la elipse."""
    h, w = gray_f.shape
    rx_inner = max(3.0, rx_px * config.inner_radius_factor)
    ry_inner = max(3.0, ry_px * config.inner_radius_factor)

    pad_x = int(math.ceil(rx_inner)) + 2
    pad_y = int(math.ceil(ry_inner)) + 2
    x0 = max(0, int(round(cx)) - pad_x)
    y0 = max(0, int(round(cy)) - pad_y)
    x1 = min(w, int(round(cx)) + pad_x + 1)
    y1 = min(h, int(round(cy)) + pad_y + 1)

    if x1 <= x0 or y1 <= y0:
        return 0.0, {"mean_darkness": 0.0, "filled_ratio": 0.0, "local_paper": 255.0}

    patch = gray_f[y0:y1, x0:x1]
    paper_patch = paper_map[y0:y1, x0:x1]
    yy, xx = np.ogrid[y0:y1, x0:x1]
    norm_dist2 = ((xx.astype(np.float32) - cx) / rx_inner) ** 2 + (
        (yy.astype(np.float32) - cy) / ry_inner
    ) ** 2
    inner_mask = norm_dist2 <= 1.0

    if not np.any(inner_mask):
        return 0.0, {"mean_darkness": 0.0, "filled_ratio": 0.0, "local_paper": 255.0}

    inner_vals = patch[inner_mask]
    inner_paper = paper_patch[inner_mask]
    local_paper_scalar = float(np.median(inner_paper))

    denom = np.maximum(inner_paper, 30.0)
    rel_dark = np.clip((inner_paper - inner_vals) / denom, 0.0, 1.0)

    mean_darkness = float(np.mean(rel_dark))
    filled_ratio = float(np.mean(rel_dark >= config.pixel_darkness_threshold))
    score = (
        config.score_mean_weight * mean_darkness
        + config.score_ratio_weight * filled_ratio
    )

    return round(float(score), 4), {
        "mean_darkness": round(mean_darkness, 4),
        "filled_ratio": round(filled_ratio, 4),
        "local_paper": round(local_paper_scalar, 1),
    }


def _build_ring_response_map(
    gray_f: np.ndarray,
    paper_map: np.ndarray,
    radius_px: float,
) -> np.ndarray:
    """Calcula un mapa de respuesta al contorno circular impreso para alinear filas con curvatura."""
    h, w = gray_f.shape
    dark = np.clip((paper_map - gray_f) / np.maximum(paper_map, 30.0), 0.0, 1.0)
    half_w = max(1, w // 2)
    half_h = max(1, h // 2)
    half_dark = cv2.resize(dark, (half_w, half_h), interpolation=cv2.INTER_AREA)

    r_h = max(3.0, radius_px * 0.5)
    k_rad = int(math.ceil(1.42 * r_h))
    k_size = 2 * k_rad + 1
    yy, xx = np.ogrid[-k_rad : k_rad + 1, -k_rad : k_rad + 1]
    dist = np.sqrt(xx.astype(np.float32) ** 2 + yy.astype(np.float32) ** 2)

    pos_mask = (dist >= 0.85 * r_h) & (dist <= 1.15 * r_h)
    neg_mask = (dist >= 1.20 * r_h) & (dist <= 1.42 * r_h)
    kernel = np.zeros((k_size, k_size), dtype=np.float32)
    if np.any(pos_mask):
        kernel[pos_mask] = 1.0 / float(np.sum(pos_mask))
    if np.any(neg_mask):
        kernel[neg_mask] = -1.0 / float(np.sum(neg_mask))

    resp_half = cv2.filter2D(half_dark, cv2.CV_32F, kernel, borderType=cv2.BORDER_REPLICATE)
    return cv2.resize(resp_half, (w, h), interpolation=cv2.INTER_LINEAR)


def _group_questions_by_columns(
    preguntas: list[dict[str, Any]],
    canvas_width: int,
    radius_px: float,
) -> list[tuple[int, dict[str, Any]]]:
    """Agrupa preguntas en columnas reales por coordenada X y las ordena verticalmente por Y."""
    if not preguntas:
        return []

    items: list[tuple[float, float, int, dict[str, Any]]] = []
    for q in preguntas:
        coords: dict[str, tuple[float, float]] = q["coordenadas_normalizadas"]
        xs = [float(pt[0]) for pt in coords.values()]
        ys = [float(pt[1]) for pt in coords.values()]
        x_anchor = min(xs)
        y_anchor = sum(ys) / float(len(ys))
        items.append((x_anchor, y_anchor, int(q["numero"]), q))

    items.sort(key=lambda t: (t[0], t[1], t[2]))
    col_gap_thresh = max(4.0 * radius_px, 0.10 * float(canvas_width))

    columns: list[list[tuple[float, float, int, dict[str, Any]]]] = []
    cur_col: list[tuple[float, float, int, dict[str, Any]]] = []
    cur_anchor_x: Optional[float] = None

    for item in items:
        x_anchor = item[0]
        if cur_anchor_x is None or abs(x_anchor - cur_anchor_x) <= col_gap_thresh:
            cur_col.append(item)
            cur_anchor_x = sum(x[0] for x in cur_col) / float(len(cur_col))
        else:
            columns.append(cur_col)
            cur_col = [item]
            cur_anchor_x = x_anchor
    if cur_col:
        columns.append(cur_col)

    ordered: list[tuple[int, dict[str, Any]]] = []
    for col_idx, col_items in enumerate(columns):
        col_items.sort(key=lambda t: (t[1], t[2]))
        for _, _, _, q in col_items:
            ordered.append((col_idx, q))
    return ordered


def _find_row_offset(
    resp_map: np.ndarray,
    coords: dict[str, tuple[float, float]],
    opciones: list[str],
    prev_offset: tuple[float, float],
    config: OMRConfig,
) -> tuple[float, float, float, bool]:
    """Busca el desplazamiento local (dx, dy) suave y retorna también señal de anillo."""
    h, w = resp_map.shape
    max_dx = int(config.align_search_dx_px)
    max_dy = int(config.align_search_dy_px)
    win_h = 2 * max_dy + 1
    win_w = 2 * max_dx + 1

    acc = np.zeros((win_h, win_w), dtype=np.float32)
    valid_opts = 0
    for opt in opciones:
        cx_f, cy_f = coords[opt]
        cx = int(round(cx_f))
        cy = int(round(cy_f))
        x0, x1 = cx - max_dx, cx + max_dx + 1
        y0, y1 = cy - max_dy, cy + max_dy + 1
        if x0 < 0 or y0 < 0 or x1 > w or y1 > h:
            continue
        acc += resp_map[y0:y1, x0:x1]
        valid_opts += 1

    if valid_opts == 0:
        return 0.0, 0.0, 0.0, False

    mean_resp = acc / float(valid_opts)
    dy_vals = np.arange(-max_dy, max_dy + 1, dtype=np.float32)[:, None]
    dx_vals = np.arange(-max_dx, max_dx + 1, dtype=np.float32)[None, :]
    prev_dx, prev_dy = float(prev_offset[0]), float(prev_offset[1])

    penalty = (
        config.align_origin_penalty * (dx_vals * dx_vals + dy_vals * dy_vals)
        + config.align_smoothness_penalty * ((dx_vals - prev_dx) ** 2 + (dy_vals - prev_dy) ** 2)
    )
    objective = mean_resp - penalty
    best_iy, best_ix = np.unravel_index(int(np.argmax(objective)), objective.shape)
    best_dx = float(best_ix - max_dx)
    best_dy = float(best_iy - max_dy)

    raw_best = float(mean_resp[best_iy, best_ix])
    raw_zero = float(mean_resp[max_dy, max_dx])
    has_prior = (abs(prev_dx) + abs(prev_dy)) > 1e-3
    accepted = raw_best >= config.align_min_response and (
        (raw_best - raw_zero) >= config.align_min_improvement
        or (has_prior and raw_best >= config.grid_min_ring_response)
    )
    if accepted:
        return best_dx, best_dy, raw_best, True

    if has_prior:
        damped_dx = float(round(prev_dx * config.align_decay_on_weak_signal))
        damped_dy = float(round(prev_dy * config.align_decay_on_weak_signal))
        damped_dx = float(np.clip(damped_dx, -max_dx, max_dx))
        damped_dy = float(np.clip(damped_dy, -max_dy, max_dy))
        raw_damped = float(mean_resp[int(damped_dy) + max_dy, int(damped_dx) + max_dx])
        return damped_dx, damped_dy, raw_damped, False

    return 0.0, 0.0, raw_zero, False


def _measure_row_ring_at_zero(
    resp_map: np.ndarray,
    coords: dict[str, tuple[float, float]],
    opciones: list[str],
) -> float:
    """Mide la respuesta media al contorno de burbuja en las coordenadas nominales (0, 0)."""
    h, w = resp_map.shape
    vals: list[float] = []
    for opt in opciones:
        cx_f, cy_f = coords[opt]
        cx = int(round(cx_f))
        cy = int(round(cy_f))
        if 0 <= cx < w and 0 <= cy < h:
            vals.append(float(resp_map[cy, cx]))
    return float(np.mean(vals)) if vals else 0.0


def validate_grid_alignment(
    row_ring_responses: list[float],
    offsets_by_col: dict[int, list[tuple[float, float]]],
    empty_baseline: float,
    config: OMRConfig,
) -> tuple[bool, Optional[str], Optional[str], dict[str, Any]]:
    """Valida post-warp que la cuadrícula de burbujas realmente encaje sobre la hoja."""
    total_filas = len(row_ring_responses)
    filas_alineadas = sum(1 for r in row_ring_responses if r >= config.grid_min_ring_response)
    tasa = round(float(filas_alineadas) / float(max(total_filas, 1)), 4)
    mediana = round(float(np.median(row_ring_responses)), 4) if row_ring_responses else 0.0
    minimo = round(float(np.min(row_ring_responses)), 4) if row_ring_responses else 0.0

    jumps: list[float] = []
    for col_offsets in offsets_by_col.values():
        for a, b in zip(col_offsets, col_offsets[1:]):
            jumps.append(float(math.hypot(b[0] - a[0], b[1] - a[1])))

    salto_max = round(max(jumps), 2) if jumps else 0.0
    salto_prom = round(float(np.mean(jumps)), 2) if jumps else 0.0
    saltos_altos = sum(1 for j in jumps if j > config.grid_max_row_jump_px)

    grid_diag: dict[str, Any] = {
        "total_filas": total_filas,
        "filas_alineadas": filas_alineadas,
        "tasa_filas_alineadas": tasa,
        "respuesta_anillo_mediana": mediana,
        "respuesta_anillo_min": minimo,
        "salto_max_px": salto_max,
        "salto_promedio_px": salto_prom,
        "filas_con_salto_alto": saltos_altos,
        "linea_base_vacia": round(empty_baseline, 4),
    }

    if not config.enable_grid_validation:
        return True, None, None, grid_diag

    reasons: list[str] = []
    if tasa < config.grid_min_aligned_row_ratio:
        reasons.append(
            f"tasa de filas alineadas baja ({filas_alineadas}/{total_filas} = {tasa:.2f} < {config.grid_min_aligned_row_ratio:.2f})"
        )
    if mediana < config.grid_min_median_ring_response:
        reasons.append(
            f"respuesta mediana de anillo insuficiente ({mediana:.3f} < {config.grid_min_median_ring_response:.3f})"
        )
    if salto_max > config.grid_max_row_jump_px:
        reasons.append(
            f"salto brusco entre filas ({salto_max:.1f} px > {config.grid_max_row_jump_px:.1f} px)"
        )
    if empty_baseline < config.grid_min_empty_baseline:
        reasons.append(
            f"línea base vacía demasiado baja ({empty_baseline:.4f} < {config.grid_min_empty_baseline:.4f})"
        )

    if reasons:
        return (
            False,
            "cuadricula_desalineada",
            "Cuadrícula desalineada o hoja deformada: " + "; ".join(reasons) + ".",
            grid_diag,
        )

    return True, None, None, grid_diag


def _classify_row(
    opciones: list[str],
    row_scores: dict[str, float],
    sheet_empty_baseline: float,
    config: OMRConfig,
) -> tuple[Optional[list[str]], str]:
    """Clasifica una fila de burbujas en [letras], o None si está sin responder."""
    scores_list = [row_scores[opt] for opt in opciones]
    row_min = min(scores_list)
    row_max = max(scores_list)
    spread = row_max - row_min

    eff_abs = max(
        config.abs_fill_threshold,
        sheet_empty_baseline + config.min_above_sheet_baseline,
    )
    eff_strong = max(config.strong_fill_threshold, sheet_empty_baseline + 0.24)

    if spread >= config.row_contrast_min:
        row_rel_thresh = max(
            eff_abs,
            row_min + config.row_delta_min,
            min(
                eff_strong,
                row_min + config.row_relative_fraction * spread,
            ),
        )
        decision_thresh = row_rel_thresh
        marked = [opt for opt in opciones if row_scores[opt] >= row_rel_thresh]
    else:
        all_marked_thresh = max(config.strong_fill_threshold, sheet_empty_baseline + 0.22)
        decision_thresh = all_marked_thresh
        if row_min >= all_marked_thresh:
            marked = list(opciones)
        else:
            marked = []

    margins = [abs(row_scores[opt] - decision_thresh) for opt in opciones]
    min_margin = min(margins) if margins else 0.0
    if min_margin >= 0.08:
        confianza = "alta"
    elif min_margin >= 0.03:
        confianza = "media"
    else:
        confianza = "baja"

    return (marked if marked else None), confianza


def read_bubbles_and_grade(
    warped_bgr: np.ndarray,
    manifest: dict[str, Any],
    answer_key: Optional[dict[int, list[str]]],
    config: OMRConfig,
) -> tuple[
    list[QuestionReading],
    Optional[GradingSummary],
    float,
    tuple[bool, Optional[str], Optional[str], dict[str, Any]],
]:
    """Evalúa las preguntas del manifest, valida alineación post-warp y calcula calificación."""
    gray = cv2.cvtColor(warped_bgr, cv2.COLOR_BGR2GRAY)
    gray_f = gray.astype(np.float32)
    radius_px = float(manifest["radio_burbuja_px"])
    xy_px = manifest.get("radio_burbuja_xy_px") or {}
    rx_px = float(xy_px.get("rx", radius_px))
    ry_px = float(xy_px.get("ry", radius_px))

    paper_map = _estimate_sheet_paper_map(gray, radius_px)
    need_ring_map = config.enable_row_alignment or config.enable_grid_validation
    ring_map = (
        _build_ring_response_map(gray_f, paper_map, radius_px)
        if need_ring_map
        else None
    )

    preguntas = manifest["preguntas"]
    grouped_questions = _group_questions_by_columns(
        preguntas, warped_bgr.shape[1], radius_px
    )
    raw_rows: list[
        tuple[dict[str, Any], dict[str, float], dict[str, dict[str, float]], list[float]]
    ] = []
    all_scores: list[float] = []
    row_ring_responses: list[float] = []
    offsets_by_col: dict[int, list[tuple[float, float]]] = {}
    prev_offset_by_col: dict[int, tuple[float, float]] = {}

    for col_idx, q in grouped_questions:
        offsets_by_col.setdefault(col_idx, [])
        prev_offset = prev_offset_by_col.get(col_idx, (0.0, 0.0))
        opciones: list[str] = q["opciones_disponibles"]
        coords: dict[str, tuple[float, float]] = q["coordenadas_normalizadas"]

        if ring_map is not None and config.enable_row_alignment:
            dx, dy, ring_resp, accepted = _find_row_offset(
                ring_map, coords, opciones, prev_offset, config
            )
            if accepted:
                prev_offset_by_col[col_idx] = (
                    0.8 * dx + 0.2 * prev_offset[0],
                    0.8 * dy + 0.2 * prev_offset[1],
                )
            else:
                prev_offset_by_col[col_idx] = (
                    prev_offset[0] * config.align_decay_on_weak_signal,
                    prev_offset[1] * config.align_decay_on_weak_signal,
                )
        elif ring_map is not None:
            dx, dy = 0.0, 0.0
            ring_resp = _measure_row_ring_at_zero(ring_map, coords, opciones)
        else:
            dx, dy = 0.0, 0.0
            ring_resp = 1.0

        row_ring_responses.append(ring_resp)
        offsets_by_col[col_idx].append((dx, dy))

        row_scores: dict[str, float] = {}
        row_details: dict[str, dict[str, float]] = {}

        for opt in opciones:
            cx, cy = coords[opt]
            score, details = _sample_bubble(
                gray_f, paper_map, cx + dx, cy + dy, rx_px, ry_px, config
            )
            row_scores[opt] = score
            row_details[opt] = details
            all_scores.append(score)

        raw_rows.append((q, row_scores, row_details, [round(dx, 1), round(dy, 1)]))

    sheet_empty_baseline = float(np.percentile(all_scores, 25.0)) if all_scores else 0.0
    grid_validation = validate_grid_alignment(
        row_ring_responses, offsets_by_col, sheet_empty_baseline, config
    )
    if not grid_validation[0]:
        return [], None, round(sheet_empty_baseline, 4), grid_validation

    # Determinar fuente de clave de respuestas
    has_external = answer_key is not None
    has_manifest_key = any(bool(q.get("respuestas_correctas")) for q in preguntas)
    clave_fuente: Optional[str] = None
    if has_external:
        clave_fuente = "externa"
    elif has_manifest_key:
        clave_fuente = "manifest"

    readings: list[QuestionReading] = []
    preguntas_con_clave = 0
    correctas = 0
    incorrectas = 0
    sin_responder = 0

    for q, row_scores, row_details, row_offset in raw_rows:
        numero = int(q["numero"])
        opciones = q["opciones_disponibles"]
        detected, confianza = _classify_row(
            opciones, row_scores, sheet_empty_baseline, config
        )

        expected: Optional[list[str]] = None
        if clave_fuente == "externa" and answer_key is not None:
            ext = answer_key.get(numero)
            if ext:
                expected = [opt for opt in ext if opt in opciones]
        elif clave_fuente == "manifest":
            man_ans = q.get("respuestas_correctas") or []
            if man_ans:
                expected = list(man_ans)

        if expected:
            preguntas_con_clave += 1
            if detected is None:
                estado = "sin_responder"
                sin_responder += 1
            elif set(detected) == set(expected):
                estado = "correcta"
                correctas += 1
            else:
                estado = "incorrecta"
                incorrectas += 1
        else:
            estado = "sin_clave"

        readings.append(
            QuestionReading(
                numero=numero,
                opciones_disponibles=list(opciones),
                respuesta_detectada=detected,
                respuestas_correctas=expected if expected else None,
                estado=estado,
                puntajes_burbujas=row_scores,
                detalles_burbujas=row_details,
                confianza=confianza,
                offset_px=row_offset,
            )
        )

    readings.sort(key=lambda item: item.numero)

    calificacion: Optional[GradingSummary] = None
    if clave_fuente is not None and preguntas_con_clave > 0:
        porcentaje = round(100.0 * correctas / preguntas_con_clave, 2)
        nota_sobre_10 = round(10.0 * correctas / preguntas_con_clave, 2)
        calificacion = GradingSummary(
            clave_fuente=clave_fuente,
            total_preguntas=len(readings),
            preguntas_con_clave=preguntas_con_clave,
            correctas=correctas,
            incorrectas=incorrectas,
            sin_responder=sin_responder,
            porcentaje=porcentaje,
            nota_sobre_10=nota_sobre_10,
        )

    return readings, calificacion, round(sheet_empty_baseline, 4), grid_validation
