"""Detección de los 4 fiduciales de esquina, resolución de rotación (hueco TL) y homografía."""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Any, Optional

import cv2
import numpy as np

from .models import FiducialCornerInfo, FiducialDetectionResult, OMRConfig

# Razón ideal del área de un fiducial (12x12 mm) respecto al ROI (183.9x247.4 mm)
IDEAL_MARKER_TO_QUAD_RATIO = (12.0 * 12.0) / (183.9 * 247.4)  # ~0.003165


@dataclass
class _Candidate:
    contour: np.ndarray
    center: np.ndarray
    area: float
    bbox: tuple[int, int, int, int]
    quad_pts: np.ndarray
    squareness: float
    contrast: float
    clipped: bool


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    """Ordena 4 puntos 2D en sentido horario respecto a su centroide (TL, TR, BR, BL)."""
    pts_arr = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    centroid = np.mean(pts_arr, axis=0)
    angles = np.arctan2(pts_arr[:, 1] - centroid[1], pts_arr[:, 0] - centroid[0])
    order = np.argsort(angles)
    return pts_arr[order]


def _estimate_illumination_bg(gray: np.ndarray) -> np.ndarray:
    """Estima el fondo suave de iluminación sin los trazos oscuros."""
    h, w = gray.shape
    scale = min(1.0, 600.0 / float(max(h, w)))
    if scale < 1.0:
        small = cv2.resize(
            gray,
            (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
            interpolation=cv2.INTER_AREA,
        )
    else:
        small = gray

    ksize = max(15, int(min(small.shape) * 0.055) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    closed = cv2.morphologyEx(small, cv2.MORPH_CLOSE, kernel)
    sigma = max(5.0, ksize * 0.35)
    blurred = cv2.GaussianBlur(closed, (0, 0), sigmaX=sigma, sigmaY=sigma)

    if scale < 1.0:
        bg = cv2.resize(blurred, (w, h), interpolation=cv2.INTER_LINEAR)
    else:
        bg = blurred
    return np.maximum(bg, 1)


def _extract_candidates(
    binary: np.ndarray,
    gray: np.ndarray,
    config: OMRConfig,
) -> list[_Candidate]:
    """Extrae candidatos cuadrados oscuros desde una máscara binaria."""
    h, w = gray.shape
    img_area = float(h * w)
    min_area = max(80.0, 0.00012 * img_area)
    max_area = 0.06 * img_area

    contours, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    raw_candidates: list[_Candidate] = []

    for cnt in contours:
        area = float(cv2.contourArea(cnt))
        if area < min_area or area > max_area:
            continue

        rect = cv2.minAreaRect(cnt)
        rw, rh = rect[1]
        if rw <= 1.0 or rh <= 1.0:
            continue

        aspect = min(rw, rh) / max(rw, rh)
        if aspect < 0.62:
            continue

        rectangularity = area / (rw * rh)
        if rectangularity < 0.68:
            continue

        hull = cv2.convexHull(cnt)
        hull_area = float(cv2.contourArea(hull))
        if hull_area <= 0.0 or (area / hull_area) < 0.82:
            continue

        peri = cv2.arcLength(cnt, True)
        if peri <= 0.0:
            continue
        approx = cv2.approxPolyDP(cnt, 0.045 * peri, True)
        if not (4 <= len(approx) <= 6):
            continue

        bx, by, bw, bh = cv2.boundingRect(cnt)
        # Verificar contraste oscuro local (descarta sombras tenues o dobleces)
        pad_x = max(4, int(round(bw * 0.45)))
        pad_y = max(4, int(round(bh * 0.45)))
        x0 = max(0, bx - pad_x)
        y0 = max(0, by - pad_y)
        x1 = min(w, bx + bw + pad_x)
        y1 = min(h, by + bh + pad_y)

        patch_outer = gray[y0:y1, x0:x1]
        patch_inner = gray[by : by + bh, bx : bx + bw]
        if patch_outer.size == 0 or patch_inner.size == 0:
            continue

        inner_dark = float(np.percentile(patch_inner, 20.0))
        outer_bright = float(np.percentile(patch_outer, 85.0))
        contrast = outer_bright - inner_dark
        if contrast < 25.0:
            continue

        moments = cv2.moments(cnt)
        if moments["m00"] <= 1e-6:
            continue
        cx = float(moments["m10"] / moments["m00"])
        cy = float(moments["m01"] / moments["m00"])

        if len(approx) == 4:
            quad_pts = _order_quad_points(approx.reshape(4, 2))
        else:
            quad_pts = _order_quad_points(cv2.boxPoints(rect))

        clipped = (
            bx <= config.border_margin_px
            or by <= config.border_margin_px
            or (bx + bw) >= (w - config.border_margin_px)
            or (by + bh) >= (h - config.border_margin_px)
        )

        squareness = 0.5 * aspect + 0.5 * min(1.0, rectangularity)
        raw_candidates.append(
            _Candidate(
                contour=cnt,
                center=np.array([cx, cy], dtype=np.float32),
                area=area,
                bbox=(bx, by, bw, bh),
                quad_pts=quad_pts,
                squareness=squareness,
                contrast=contrast,
                clipped=clipped,
            )
        )

    # Deduplicar contornos anidados (conservar el marco exterior del marcador TL, descartar el hueco interno)
    raw_candidates.sort(key=lambda c: c.area, reverse=True)
    deduped: list[_Candidate] = []
    for cand in raw_candidates:
        cx, cy = float(cand.center[0]), float(cand.center[1])
        duplicate = False
        for kept in deduped:
            kx, ky, kw, kh = kept.bbox
            dist = float(np.linalg.norm(cand.center - kept.center))
            inside_kept = (kx <= cx <= kx + kw) and (ky <= cy <= ky + kh)
            if inside_kept or dist < 0.5 * max(kw, kh):
                duplicate = True
                break
        if not duplicate:
            deduped.append(cand)

    return deduped


def _score_quartet(
    quartet: tuple[_Candidate, _Candidate, _Candidate, _Candidate],
    img_area: float,
    config: OMRConfig,
) -> Optional[tuple[float, list[_Candidate]]]:
    """Evalúa si 4 candidatos forman un rectángulo proyectivo consistente con el ROI de la hoja."""
    centers = np.array([c.center for c in quartet], dtype=np.float32)
    centroid = np.mean(centers, axis=0)
    angles = np.arctan2(centers[:, 1] - centroid[1], centers[:, 0] - centroid[0])
    order = np.argsort(angles)
    ordered_cands = [quartet[int(i)] for i in order]
    pts = np.array([c.center for c in ordered_cands], dtype=np.float32)

    if not cv2.isContourConvex(pts.reshape(-1, 1, 2)):
        return None

    quad_area = float(cv2.contourArea(pts))
    if quad_area < config.min_quad_area_ratio * img_area:
        return None

    areas = [c.area for c in ordered_cands]
    if max(areas) / max(min(areas), 1.0) > 2.6:
        return None

    mean_marker_area = float(np.mean(areas))
    marker_to_quad = mean_marker_area / max(quad_area, 1.0)
    if not (0.0010 <= marker_to_quad <= 0.0085):
        return None

    e0 = float(np.linalg.norm(pts[1] - pts[0]))
    e1 = float(np.linalg.norm(pts[2] - pts[1]))
    e2 = float(np.linalg.norm(pts[3] - pts[2]))
    e3 = float(np.linalg.norm(pts[0] - pts[3]))
    if min(e0, e1, e2, e3) < 20.0:
        return None

    opp_ratio_a = max(e0, e2) / min(e0, e2)
    opp_ratio_b = max(e1, e3) / min(e1, e3)
    if opp_ratio_a > 1.65 or opp_ratio_b > 1.65:
        return None

    avg_pair_a = 0.5 * (e0 + e2)
    avg_pair_b = 0.5 * (e1 + e3)
    quad_aspect = min(avg_pair_a, avg_pair_b) / max(avg_pair_a, avg_pair_b)
    if not (config.aspect_min <= quad_aspect <= config.aspect_max):
        return None

    ratio_err = abs(math.log(max(marker_to_quad, 1e-6) / IDEAL_MARKER_TO_QUAD_RATIO))
    aspect_err = abs(quad_aspect - config.expected_roi_aspect)
    mean_sq = float(np.mean([c.squareness for c in ordered_cands]))
    mean_contrast = float(np.mean([min(c.contrast, 180.0) / 180.0 for c in ordered_cands]))

    score = (
        2.5 * (quad_area / img_area)
        + 1.5 * mean_sq
        + 1.0 * mean_contrast
        - 1.8 * ratio_err
        - 2.2 * aspect_err
    )
    return score, ordered_cands


def _select_best_quartet(
    candidates: list[_Candidate],
    img_area: float,
    config: OMRConfig,
) -> Optional[list[_Candidate]]:
    if len(candidates) < 4:
        return None

    ranked = sorted(
        candidates,
        key=lambda c: (c.squareness * min(c.contrast, 180.0) * math.sqrt(c.area)),
        reverse=True,
    )[:20]

    best_score = -1e9
    best_ordered: Optional[list[_Candidate]] = None

    for combo in itertools.combinations(ranked, 4):
        res = _score_quartet(combo, img_area, config)
        if res is None:
            continue
        score, ordered = res
        if score > best_score:
            best_score = score
            best_ordered = ordered

    return best_ordered


def _measure_hollow_score(cand: _Candidate, gray: np.ndarray) -> float:
    """Mide el hueco interior blanco (5x5 mm) dentro del fiducial (12x12 mm)."""
    patch_size = 48
    dst = np.array(
        [
            [0.0, 0.0],
            [patch_size - 1.0, 0.0],
            [patch_size - 1.0, patch_size - 1.0],
            [0.0, patch_size - 1.0],
        ],
        dtype=np.float32,
    )
    m = cv2.getPerspectiveTransform(cand.quad_pts, dst)
    patch = cv2.warpPerspective(gray, m, (patch_size, patch_size), flags=cv2.INTER_LINEAR)

    # Anillo exterior del marco negro (8%-25% desde el borde, dentro del marco de 29.2%)
    outer_mask = np.zeros((patch_size, patch_size), dtype=bool)
    outer_mask[4:44, 4:44] = True
    outer_mask[11:37, 11:37] = False
    ring_val = float(np.median(patch[outer_mask]))

    # Núcleo interior (37.5%-62.5%, dentro del hueco blanco de 41.7%)
    core_val = float(np.median(patch[18:30, 18:30]))

    h, w = gray.shape
    bx, by, bw, bh = cand.bbox
    pad_x = max(6, int(round(bw * 0.55)))
    pad_y = max(6, int(round(bh * 0.55)))
    x0 = max(0, bx - pad_x)
    y0 = max(0, by - pad_y)
    x1 = min(w, bx + bw + pad_x)
    y1 = min(h, by + bh + pad_y)
    paper_val = float(np.percentile(gray[y0:y1, x0:x1], 85.0))

    denom = max(paper_val - ring_val, 20.0)
    return float((core_val - ring_val) / denom)


def detect_and_warp(
    image: np.ndarray,
    canvas_width: int,
    canvas_height: int,
    config: OMRConfig,
) -> FiducialDetectionResult:
    """Detecta los 4 marcadores de esquina, resuelve orientación por hueco TL y aplana el ROI."""
    h, w = image.shape[:2]
    img_area = float(h * w)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # 1) Normalización de iluminación para tolerar sombras sobre la hoja
    bg = _estimate_illumination_bg(gray)
    norm = cv2.divide(gray, bg, scale=255)
    _, bin_norm_otsu = cv2.threshold(norm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    block_size = max(51, int(min(h, w) * 0.085) | 1)
    bin_adapt = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        block_size,
        12,
    )
    _, bin_raw_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    ordered_quartet: Optional[list[_Candidate]] = None
    all_candidates_debug: list[dict[str, Any]] = []

    for binary in (bin_norm_otsu, bin_adapt, bin_raw_otsu):
        candidates = _extract_candidates(binary, gray, config)
        if not all_candidates_debug and candidates:
            all_candidates_debug = [
                {
                    "center": [round(float(c.center[0]), 1), round(float(c.center[1]), 1)],
                    "bbox": list(c.bbox),
                    "area": round(c.area, 1),
                }
                for c in candidates[:25]
            ]
        quartet = _select_best_quartet(candidates, img_area, config)
        if quartet is not None:
            ordered_quartet = quartet
            break

    if ordered_quartet is None:
        return FiducialDetectionResult(
            ok=False,
            motivo="marcadores_no_detectados",
            detalle="No se detectaron los 4 marcadores fiduciales de esquina con geometría válida.",
            candidates_debug=all_candidates_debug,
        )

    if any(c.clipped for c in ordered_quartet):
        return FiducialDetectionResult(
            ok=False,
            motivo="hoja_fuera_de_encuadre",
            detalle="Al menos un marcador fiducial toca o sale del borde de la imagen.",
            candidates_debug=all_candidates_debug,
        )

    # Identificar cuál de los 4 marcadores tiene el hueco interior 5x5 mm (TL)
    hollow_scores = [_measure_hollow_score(c, gray) for c in ordered_quartet]
    sorted_indices = sorted(range(4), key=lambda idx: hollow_scores[idx], reverse=True)
    best_idx = sorted_indices[0]
    second_idx = sorted_indices[1]
    s_best = hollow_scores[best_idx]
    s_second = hollow_scores[second_idx]

    if (
        s_best < config.hollow_min_score
        or s_second > config.solid_max_score
        or (s_best - s_second) < config.hollow_margin_min
    ):
        return FiducialDetectionResult(
            ok=False,
            motivo="orientacion_ambigua",
            detalle=(
                f"No se pudo distinguir el marcador hueco TL de los 3 sólidos "
                f"(mejor={s_best:.2f}, segundo={s_second:.2f})."
            ),
            candidates_debug=all_candidates_debug,
        )

    # Rotar cíclicamente la lista horaria para que TL quede en índice 0: [TL, TR, BR, BL]
    rotated = ordered_quartet[best_idx:] + ordered_quartet[:best_idx]
    rotated_scores = hollow_scores[best_idx:] + hollow_scores[:best_idx]
    corner_ids = ("TL", "TR", "BR", "BL")

    pts = np.array([c.center for c in rotated], dtype=np.float32)
    avg_w = 0.5 * (
        float(np.linalg.norm(pts[1] - pts[0])) + float(np.linalg.norm(pts[2] - pts[3]))
    )
    avg_h = 0.5 * (
        float(np.linalg.norm(pts[3] - pts[0])) + float(np.linalg.norm(pts[2] - pts[1]))
    )
    oriented_aspect = avg_w / max(avg_h, 1.0)
    if not (config.aspect_min <= oriented_aspect <= config.aspect_max):
        return FiducialDetectionResult(
            ok=False,
            motivo="orientacion_ambigua",
            detalle=(
                f"Relación de aspecto tras asignar TL ({oriented_aspect:.2f}) "
                "incompatible con hoja Carta vertical."
            ),
            candidates_debug=all_candidates_debug,
        )

    dst_pts = np.array(
        [
            [0.0, 0.0],
            [float(canvas_width), 0.0],
            [float(canvas_width), float(canvas_height)],
            [0.0, float(canvas_height)],
        ],
        dtype=np.float32,
    )

    homography = cv2.getPerspectiveTransform(pts, dst_pts)
    warped = cv2.warpPerspective(
        image,
        homography,
        (canvas_width, canvas_height),
        flags=cv2.INTER_LINEAR,
    )

    dx = float(pts[1][0] - pts[0][0])
    dy = float(pts[1][1] - pts[0][1])
    rotation_deg = math.degrees(math.atan2(dy, dx))
    quadrant = int((round(rotation_deg / 90.0) * 90) % 360)

    corners_info: dict[str, FiducialCornerInfo] = {}
    for cid, cand, hscore in zip(corner_ids, rotated, rotated_scores):
        corners_info[cid] = FiducialCornerInfo(
            id=cid,
            center_px=[round(float(cand.center[0]), 2), round(float(cand.center[1]), 2)],
            area_px=round(cand.area, 1),
            hollow_score=round(float(hscore), 3),
            clipped=cand.clipped,
        )

    return FiducialDetectionResult(
        ok=True,
        corners=corners_info,
        homography=homography,
        warped_image=warped,
        rotation_deg=round(rotation_deg, 2),
        orientation_quadrant_deg=quadrant,
        candidates_debug=all_candidates_debug,
    )
