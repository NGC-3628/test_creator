"""Carga y validación de `layout_manifest.json` y clave de respuestas opcional."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional, Union

VALID_OPTIONS = ("A", "B", "C", "D", "E")


def _load_json_source(source: Union[dict[str, Any], str, Path], label: str) -> dict[str, Any]:
    if isinstance(source, dict):
        return source
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de {label}: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"El archivo de {label} debe contener un objeto JSON raíz.")
    return data


def _normalize_option_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [raw]
    elif isinstance(raw, (list, tuple, set)):
        items = list(raw)
    else:
        raise ValueError(f"Formato inválido para lista de opciones: {raw!r}")

    normalized: list[str] = []
    for item in items:
        letter = str(item).strip().upper()
        if letter and letter in VALID_OPTIONS and letter not in normalized:
            normalized.append(letter)
    return sorted(normalized)


DEFAULT_ROI_WIDTH_MM = 183.9
DEFAULT_ROI_HEIGHT_MM = 247.4
DEFAULT_FIDUCIAL_AREA_MM2 = 12.0 * 12.0


def _extract_fiducial_geometry(geometria: dict[str, Any]) -> dict[str, Any]:
    """Deriva aspecto del ROI y razón área fiducial/ROI desde `manifest['geometria']` con respaldo Carta."""
    roi_w = DEFAULT_ROI_WIDTH_MM
    roi_h = DEFAULT_ROI_HEIGHT_MM
    fuente = "default_letter"

    roi_mm = geometria.get("roi_mm")
    if isinstance(roi_mm, dict):
        try:
            w_val = float(roi_mm["width"])
            h_val = float(roi_mm["height"])
            if w_val > 0.0 and h_val > 0.0:
                roi_w = w_val
                roi_h = h_val
                fuente = "manifest"
        except (KeyError, TypeError, ValueError):
            pass

    fid_areas: list[float] = []
    fid_mm = geometria.get("fiduciales_mm")
    if isinstance(fid_mm, dict):
        for spec in fid_mm.values():
            if not isinstance(spec, dict):
                continue
            rect = spec.get("rect_mm")
            if isinstance(rect, dict):
                try:
                    fw = float(rect["width"])
                    fh = float(rect["height"])
                    if fw > 0.0 and fh > 0.0:
                        fid_areas.append(fw * fh)
                except (KeyError, TypeError, ValueError):
                    pass

    if fid_areas:
        mean_fid_area = sum(fid_areas) / float(len(fid_areas))
        fuente = "manifest"
    else:
        mean_fid_area = DEFAULT_FIDUCIAL_AREA_MM2

    roi_area = roi_w * roi_h
    return {
        "expected_roi_aspect": round(roi_w / roi_h, 6),
        "ideal_marker_to_quad_ratio": round(mean_fid_area / roi_area, 6),
        "fuente": fuente,
    }


def load_manifest(manifest_or_path: Union[dict[str, Any], str, Path]) -> dict[str, Any]:
    """Valida y normaliza el contrato de `layout_manifest.json` sin requerir QR."""
    raw = _load_json_source(manifest_or_path, "manifest")

    canvas = raw.get("canvas_normalizado")
    if not isinstance(canvas, dict) or "width" not in canvas or "height" not in canvas:
        raise ValueError("El manifest debe incluir 'canvas_normalizado' con 'width' y 'height'.")

    canvas_w = int(canvas["width"])
    canvas_h = int(canvas["height"])
    if canvas_w <= 0 or canvas_h <= 0:
        raise ValueError("'canvas_normalizado' debe tener dimensiones positivas.")

    if "radio_burbuja_px" not in raw:
        raise ValueError("El manifest debe incluir 'radio_burbuja_px'.")
    radio_px = float(raw["radio_burbuja_px"])
    if radio_px <= 0:
        raise ValueError("'radio_burbuja_px' debe ser mayor que cero.")

    preguntas = raw.get("preguntas")
    if not isinstance(preguntas, list) or len(preguntas) == 0:
        raise ValueError("El manifest debe incluir una lista no vacía en 'preguntas'.")

    validated_questions: list[dict[str, Any]] = []
    for idx, q in enumerate(preguntas):
        if not isinstance(q, dict):
            raise ValueError(f"Pregunta inválida en índice {idx}.")
        if "numero" not in q or "opciones_disponibles" not in q or "coordenadas_normalizadas" not in q:
            raise ValueError(
                f"La pregunta en índice {idx} debe incluir 'numero', "
                "'opciones_disponibles' y 'coordenadas_normalizadas'."
            )
        numero = int(q["numero"])
        opciones = [str(o).strip().upper() for o in q["opciones_disponibles"]]
        if not opciones:
            raise ValueError(f"La pregunta {numero} no tiene 'opciones_disponibles'.")

        coords_raw = q["coordenadas_normalizadas"]
        if not isinstance(coords_raw, dict):
            raise ValueError(f"'coordenadas_normalizadas' inválido en pregunta {numero}.")

        coords: dict[str, tuple[float, float]] = {}
        for opt in opciones:
            if opt not in coords_raw:
                raise ValueError(
                    f"Falta la coordenada normalizada para la opción '{opt}' en pregunta {numero}."
                )
            pt = coords_raw[opt]
            if not isinstance(pt, (list, tuple)) or len(pt) != 2:
                raise ValueError(f"Coordenada inválida para '{opt}' en pregunta {numero}: {pt!r}")
            coords[opt] = (float(pt[0]), float(pt[1]))

        correctas = _normalize_option_list(q.get("respuestas_correctas", []))
        correctas = [c for c in correctas if c in opciones]

        validated_questions.append(
            {
                "numero": numero,
                "opciones_disponibles": opciones,
                "respuestas_correctas": correctas,
                "coordenadas_normalizadas": coords,
            }
        )

    geometria = raw.get("geometria") if isinstance(raw.get("geometria"), dict) else {}
    xy_px = geometria.get("radio_burbuja_xy_px") if isinstance(geometria, dict) else None
    if isinstance(xy_px, dict) and "rx" in xy_px and "ry" in xy_px:
        rx_px = float(xy_px["rx"])
        ry_px = float(xy_px["ry"])
    else:
        rx_px = radio_px
        ry_px = radio_px

    metadatos_raw = raw.get("metadatos") if isinstance(raw.get("metadatos"), dict) else {}

    return {
        "metadatos": dict(metadatos_raw),
        "canvas_normalizado": {"width": canvas_w, "height": canvas_h},
        "radio_burbuja_px": radio_px,
        "radio_burbuja_xy_px": {"rx": rx_px, "ry": ry_px},
        "total_preguntas": int(raw.get("total_preguntas", len(validated_questions))),
        "geometria": dict(geometria),
        "geometria_fiduciales": _extract_fiducial_geometry(geometria),
        "preguntas": validated_questions,
    }


def load_answer_key(
    answer_key_or_path: Optional[Union[dict[str, Any], str, Path]],
) -> Optional[dict[int, list[str]]]:
    """Carga una clave externa opcional soportando 3 formatos JSON flexibles."""
    if answer_key_or_path is None:
        return None

    raw = _load_json_source(answer_key_or_path, "clave de respuestas")
    parsed: dict[int, list[str]] = {}

    # Formato 3: estructura completa tipo layout_manifest.json
    if "preguntas" in raw and isinstance(raw["preguntas"], list):
        for entry in raw["preguntas"]:
            if not isinstance(entry, dict) or "numero" not in entry:
                continue
            num = int(entry["numero"])
            parsed[num] = _normalize_option_list(
                entry.get("respuestas_correctas", entry.get("respuestas", []))
            )
        return parsed

    # Formato 2: contenedor {"respuestas": ...} / {"clave": ...} / {"answers": ...}
    container = None
    for key in ("respuestas", "clave", "answers"):
        if key in raw:
            container = raw[key]
            break

    if container is not None:
        if isinstance(container, list):
            for entry in container:
                if isinstance(entry, dict) and "numero" in entry:
                    num = int(entry["numero"])
                    ans = entry.get(
                        "respuestas_correctas",
                        entry.get("respuesta", entry.get("correctas", [])),
                    )
                    parsed[num] = _normalize_option_list(ans)
            return parsed
        if isinstance(container, dict):
            raw = container

    # Formato 1: diccionario plano {"1": ["A"], "2": "B", ...}
    for k, v in raw.items():
        if str(k).strip().isdigit():
            parsed[int(str(k).strip())] = _normalize_option_list(v)

    return parsed
