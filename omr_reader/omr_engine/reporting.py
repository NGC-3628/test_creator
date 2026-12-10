"""Formateo de reportes .txt/.json y escritura de artefactos de salida."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Union

import cv2

from .models import SheetReadResult


def format_simple_answers(result: SheetReadResult) -> str:
    """Devuelve la lista simple línea por línea con las respuestas circuladas (ej. '1 A')."""
    if not result.valida:
        return ""
    lines = []
    for r in result.respuestas:
        ans = ",".join(r.respuesta_detectada) if r.respuesta_detectada else "-"
        lines.append(f"{r.numero} {ans}")
    return "\n".join(lines)


def format_text_report(result: SheetReadResult) -> str:
    """Genera un reporte de texto legible en español con el resultado OMR."""
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("REPORTE DE LECTURA OMR")
    lines.append("=" * 72)
    lines.append(f"Estado de validación : {'VALIDA' if result.valida else 'INVALIDA'}")
    if not result.valida:
        lines.append(f"Motivo               : {result.motivo or 'desconocido'}")
        if result.detalle:
            lines.append(f"Detalle              : {result.detalle}")

    examen = result.metadatos.get("examen", {})
    if examen:
        lines.append("-" * 72)
        lines.append("METADATOS DEL EXAMEN")
        lines.append(f"Título               : {examen.get('titulo', 'N/A')}")
        lines.append(f"Tipo / Grado / Secc. : {examen.get('tipo_examen', '')} | {examen.get('grado', '')} | {examen.get('seccion', '')}")
        lines.append(f"Fecha                : {examen.get('fecha', '') or 'N/A'}")
        lines.append(f"Modo calibración     : {'Sí' if examen.get('modo_calibracion') else 'No'}")
        lines.append(f"QR en diseño         : {'Sí' if examen.get('incluir_qr') else 'No (desactivado)'}")

    calidad = result.metadatos.get("calidad_imagen", {})
    lines.append("-" * 72)
    lines.append("DIAGNÓSTICO DE CAPTURA")
    if calidad:
        lines.append(
            f"Resolución           : {calidad.get('width_px', '?')} x {calidad.get('height_px', '?')} px"
        )
        lines.append(
            f"Nitidez (bordes/pico): {calidad.get('edge_laplacian_var', '?')} / {calidad.get('peak_laplacian', '?')}"
        )
    if result.valida:
        lines.append(f"Rotación detectada   : {result.metadatos.get('rotacion_grados', 0.0)} deg")
        lines.append(f"Línea base vacía     : {result.metadatos.get('linea_base_vacia', 0.0):.4f}")

    if not result.valida:
        lines.append("=" * 72)
        return "\n".join(lines) + "\n"

    if result.calificacion is not None:
        c = result.calificacion
        lines.append("-" * 72)
        lines.append(f"RESUMEN DE CALIFICACIÓN (clave: {c.clave_fuente})")
        lines.append(f"Preguntas evaluadas  : {c.total_preguntas} (con clave: {c.preguntas_con_clave})")
        lines.append(f"Correctas            : {c.correctas}")
        lines.append(f"Incorrectas          : {c.incorrectas}")
        lines.append(f"Sin responder        : {c.sin_responder}")
        lines.append(f"Porcentaje           : {c.porcentaje:.2f}%")
        lines.append(f"Nota sobre 10        : {c.nota_sobre_10:.2f} / 10.00")

    lines.append("-" * 72)
    lines.append("RESUMEN SIMPLE (CIRCULADAS)")
    lines.append(format_simple_answers(result))

    lines.append("-" * 72)
    lines.append("RESPUESTAS DETECTADAS POR PREGUNTA")
    lines.append(f"{'#':>3}  {'Detectada':<11} {'Clave':<11} {'Estado':<14} {'Conf.':<6} Puntajes")
    lines.append("-" * 72)

    for r in result.respuestas:
        det = ",".join(r.respuesta_detectada) if r.respuesta_detectada else "null"
        clave = ",".join(r.respuestas_correctas) if r.respuestas_correctas else "-"
        puntajes = " ".join(f"{opt}:{val:.2f}" for opt, val in r.puntajes_burbujas.items())
        lines.append(
            f"{r.numero:>3}  {det:<11} {clave:<11} {r.estado:<14} {r.confianza:<6} {puntajes}"
        )

    lines.append("=" * 72)
    return "\n".join(lines) + "\n"


def save_outputs(
    result: SheetReadResult,
    output_dir: Union[str, Path],
    prefix: str = "resultado",
    save_debug: bool = True,
) -> dict[str, Path]:
    """Guarda .json, .txt y debug_overlay.png en `output_dir`."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    written: dict[str, Path] = {}

    json_file = out_path / f"{prefix}.json"
    with json_file.open("w", encoding="utf-8") as fh:
        json.dump(result.to_dict(), fh, ensure_ascii=False, indent=2)
    written["json"] = json_file

    txt_file = out_path / f"{prefix}.txt"
    with txt_file.open("w", encoding="utf-8") as fh:
        fh.write(format_text_report(result))
    written["txt"] = txt_file

    if save_debug and result.debug_image is not None:
        debug_file = out_path / "debug_overlay.png"
        cv2.imwrite(str(debug_file), result.debug_image)
        written["debug_overlay"] = debug_file

    return written
