"""CLI local para calibrar y leer hojas OMR impresas en láser."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from omr_engine import OMRConfig, format_simple_answers, read_sheet, save_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Lector local de hojas de respuestas OMR (Carta, lápiz HB/2B)."
    )
    parser.add_argument(
        "--image",
        required=True,
        help="Ruta a la fotografía o escaneo de la hoja de respuestas.",
    )
    parser.add_argument(
        "--manifest",
        required=True,
        help="Ruta al archivo layout_manifest.json generado por OMR Studio.",
    )
    parser.add_argument(
        "--answer-key",
        default=None,
        help="Ruta opcional a JSON externo con la clave de respuestas.",
    )
    parser.add_argument(
        "--output-dir",
        default="./output",
        help="Directorio de salida para .json, .txt y debug_overlay.png (por defecto: ./output).",
    )
    parser.add_argument(
        "--prefix",
        default=None,
        help="Prefijo para los archivos .json y .txt (por defecto: <nombre_imagen>_omr).",
    )
    parser.add_argument(
        "--no-debug",
        action="store_true",
        help="Desactiva la generación de debug_overlay.png.",
    )
    parser.add_argument(
        "--min-fill",
        type=float,
        default=None,
        help="Sobrescribe el umbral absoluto mínimo de relleno (abs_fill_threshold, ej. 0.24).",
    )
    parser.add_argument(
        "--blur-threshold",
        type=float,
        default=None,
        help="Sobrescribe el umbral de nitidez en bordes (blur_edge_laplacian_threshold).",
    )
    parser.add_argument(
        "--simple",
        action="store_true",
        help="Imprime únicamente la lista simple de respuestas circuladas (ej. '1 A').",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = OMRConfig()
    if args.min_fill is not None:
        config.abs_fill_threshold = args.min_fill
    if args.blur_threshold is not None:
        config.blur_edge_laplacian_threshold = args.blur_threshold

    image_path = Path(args.image)
    prefix = args.prefix or f"{image_path.stem}_omr"

    result = read_sheet(
        image=image_path,
        manifest=args.manifest,
        answer_key=args.answer_key,
        config=config,
        return_debug_image=not args.no_debug,
    )

    written = save_outputs(
        result=result,
        output_dir=args.output_dir,
        prefix=prefix,
        save_debug=not args.no_debug,
    )

    if args.simple:
        if result.valida:
            print(format_simple_answers(result))
        else:
            print(f"[INVALIDA] Motivo: {result.motivo}")
            if result.detalle:
                print(f"Detalle: {result.detalle}")
        return 0 if result.valida else 2

    if result.valida:
        print(f"[OK] Hoja válida | Preguntas evaluadas: {result.total_preguntas}")
        if result.calificacion is not None:
            c = result.calificacion
            print(
                f"     Calificación ({c.clave_fuente}): {c.correctas}/{c.preguntas_con_clave} "
                f"({c.porcentaje:.2f}% | Nota {c.nota_sobre_10:.2f}/10)"
            )
        print("\nRespuestas circuladas:")
        print(format_simple_answers(result))
        print()
    else:
        print(f"[INVALIDA] Motivo: {result.motivo}")
        if result.detalle:
            print(f"           Detalle: {result.detalle}")

    for kind, path in written.items():
        print(f"  - {kind}: {path}")

    return 0 if result.valida else 2


if __name__ == "__main__":
    sys.exit(main())
