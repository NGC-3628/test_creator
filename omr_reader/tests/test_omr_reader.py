"""Pruebas sintéticas de extremo a extremo para el motor OMR (`omr_reader`)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

READER_ROOT = Path(__file__).resolve().parent.parent
if str(READER_ROOT) not in sys.path:
    sys.path.insert(0, str(READER_ROOT))

from omr_engine import OMRConfig, read_sheet  # noqa: E402

# Constantes exactas de src/core/omrConstants.ts
ALL_OPTIONS = ("A", "B", "C", "D", "E")
PAGE_WIDTH_MM = 215.9
PAGE_HEIGHT_MM = 279.4
QUIET_ZONE_MM = 10.0
FIDUCIAL_SIZE_MM = 12.0
TL_HOLE_SIZE_MM = 5.0
ROI_X_MM = QUIET_ZONE_MM + FIDUCIAL_SIZE_MM / 2.0  # 16.0
ROI_Y_MM = QUIET_ZONE_MM + FIDUCIAL_SIZE_MM / 2.0  # 16.0
ROI_WIDTH_MM = (PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM / 2.0) - ROI_X_MM  # 183.9
ROI_HEIGHT_MM = (PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM / 2.0) - ROI_Y_MM  # 247.4

CANVAS_W = 1500
CANVAS_H = 2000
SCALE_X = CANVAS_W / ROI_WIDTH_MM
SCALE_Y = CANVAS_H / ROI_HEIGHT_MM

GRID_TOP_MM = ROI_Y_MM + ROI_HEIGHT_MM * 0.18
GRID_BOTTOM_MM = ROI_Y_MM + ROI_HEIGHT_MM * 0.97
GRID_HEIGHT_MM = GRID_BOTTOM_MM - GRID_TOP_MM
COL_HEADER_HEIGHT_MM = 6.0
ROW_HEIGHT_MM = (GRID_HEIGHT_MM - COL_HEADER_HEIGHT_MM) / 30.0
BUBBLE_RADIUS_MM = 2.25
BUBBLE_SPACING_MM = 7.5
COL_0_X_MM = 26.0
COL_1_X_MM = 115.9
COL_FIRST_BUBBLE_OFFSET_MM = 31.0

QR_X_MM = 159.9
QR_Y_MM = 21.792
QR_SIZE_MM = 28.0


def _mm_to_norm(x_mm: float, y_mm: float) -> list[float]:
    return [
        round((x_mm - ROI_X_MM) * SCALE_X, 2),
        round((y_mm - ROI_Y_MM) * SCALE_Y, 2),
    ]


def build_synthetic_manifest(
    question_specs: list[tuple[int, int, list[str]]],
    incluir_qr: bool = False,
) -> dict:
    """Construye un layout_manifest.json idéntico al generado por manifestGenerator.ts."""
    preguntas = []
    for numero, num_opts, correctas in question_specs:
        opciones = list(ALL_OPTIONS[:num_opts])
        col = 0 if numero <= 30 else 1
        row_in_col = (numero - 1) % 30
        col_x = COL_0_X_MM if col == 0 else COL_1_X_MM
        first_cx = col_x + COL_FIRST_BUBBLE_OFFSET_MM
        cy_mm = GRID_TOP_MM + COL_HEADER_HEIGHT_MM + row_in_col * ROW_HEIGHT_MM + ROW_HEIGHT_MM / 2.0

        coords = {}
        for idx, opt in enumerate(opciones):
            cx_mm = first_cx + idx * BUBBLE_SPACING_MM
            coords[opt] = _mm_to_norm(cx_mm, cy_mm)

        preguntas.append(
            {
                "numero": numero,
                "opciones_disponibles": opciones,
                "respuestas_correctas": list(correctas),
                "coordenadas_normalizadas": coords,
            }
        )

    rx = round(BUBBLE_RADIUS_MM * SCALE_X, 2)
    ry = round(BUBBLE_RADIUS_MM * SCALE_Y, 2)
    return {
        "metadatos": {
            "titulo": "Examen Simulado Calibración",
            "tipo_examen": "Parcial",
            "grado": "3° Sec.",
            "seccion": "A",
            "fecha": "2026-12-05",
            "modo_calibracion": True,
            "incluir_qr": incluir_qr,
            "qr_contenido": "OMR-TEST" if incluir_qr else "",
            "version_esquema": "1.0.0",
            "generado_en": "2026-12-05T00:00:00Z",
        },
        "canvas_normalizado": {"width": CANVAS_W, "height": CANVAS_H},
        "radio_burbuja_px": round((rx + ry) / 2.0, 2),
        "total_preguntas": len(preguntas),
        "geometria": {
            "formato_hoja": "LETTER",
            "hoja_mm": {"width": PAGE_WIDTH_MM, "height": PAGE_HEIGHT_MM},
            "margen_seguridad_mm": QUIET_ZONE_MM,
            "referencia_roi": "centros_fiduciales",
            "radio_burbuja_mm": BUBBLE_RADIUS_MM,
            "radio_burbuja_xy_px": {"rx": rx, "ry": ry},
            "espaciado_burbujas_mm": BUBBLE_SPACING_MM,
        },
        "preguntas": preguntas,
    }


def render_synthetic_sheet(
    manifest: dict,
    marked_answers: dict[int, list[str]],
    pencil_mode_by_q: Optional[dict[int, str]] = None,
    px_per_mm: float = 8.0,
    include_tl_hole: bool = True,
    hide_corner: Optional[str] = None,
    draw_qr: bool = False,
    add_shadow: bool = False,
    rotate_k_90: int = 0,
    perspective_desk: bool = False,
    seed: int = 42,
) -> np.ndarray:
    """Renderiza una hoja Carta realista con marcas de lápiz HB/2B y condiciones de captura."""
    rng = np.random.default_rng(seed)
    pw = int(round(PAGE_WIDTH_MM * px_per_mm))
    ph = int(round(PAGE_HEIGHT_MM * px_per_mm))
    img = np.full((ph, pw, 3), 248, dtype=np.uint8)

    def mm_pt(x_mm: float, y_mm: float) -> tuple[int, int]:
        return int(round(x_mm * px_per_mm)), int(round(y_mm * px_per_mm))

    # 1) Fiduciales de 12x12 mm
    fid_rects = {
        "TL": (QUIET_ZONE_MM, QUIET_ZONE_MM),
        "TR": (PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM, QUIET_ZONE_MM),
        "BL": (QUIET_ZONE_MM, PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM),
        "BR": (
            PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
            PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
        ),
    }
    for cid, (fx, fy) in fid_rects.items():
        if hide_corner == cid:
            continue
        p0 = mm_pt(fx, fy)
        p1 = mm_pt(fx + FIDUCIAL_SIZE_MM, fy + FIDUCIAL_SIZE_MM)
        cv2.rectangle(img, p0, p1, (16, 16, 16), -1)
        if cid == "TL" and include_tl_hole:
            off = (FIDUCIAL_SIZE_MM - TL_HOLE_SIZE_MM) / 2.0
            h0 = mm_pt(fx + off, fy + off)
            h1 = mm_pt(fx + off + TL_HOLE_SIZE_MM, fy + off + TL_HOLE_SIZE_MM)
            cv2.rectangle(img, h0, h1, (248, 248, 248), -1)

    # 2) Encabezado y línea divisoria
    cv2.putText(
        img,
        "HOJA DE RESPUESTAS OMR - CALIBRACION",
        mm_pt(26.0, 22.0),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (25, 25, 25),
        2,
        cv2.LINE_AA,
    )
    cv2.line(img, mm_pt(26.0, 58.0), mm_pt(189.9, 58.0), (205, 205, 205), 2)

    # 3) Código QR simulado con 3 patrones de búsqueda (28x28 mm)
    if draw_qr:
        modules = 25
        mod_mm = QR_SIZE_MM / modules
        qr_mat = rng.integers(0, 2, size=(modules, modules), dtype=np.uint8)
        for r0, c0 in ((0, 0), (0, modules - 7), (modules - 7, 0)):
            qr_mat[r0 : r0 + 7, c0 : c0 + 7] = 1
            qr_mat[r0 + 1 : r0 + 6, c0 + 1 : c0 + 6] = 0
            qr_mat[r0 + 2 : r0 + 5, c0 + 2 : c0 + 5] = 1
        for r in range(modules):
            for c in range(modules):
                if qr_mat[r, c]:
                    q0 = mm_pt(QR_X_MM + c * mod_mm, QR_Y_MM + r * mod_mm)
                    q1 = mm_pt(QR_X_MM + (c + 1) * mod_mm, QR_Y_MM + (r + 1) * mod_mm)
                    cv2.rectangle(img, q0, q1, (15, 15, 15), -1)

    # 4) Preguntas y burbujas
    r_px = int(round(BUBBLE_RADIUS_MM * px_per_mm))
    stroke_px = max(2, int(round(0.42 * px_per_mm)))
    pencil_mode_by_q = pencil_mode_by_q or {}

    for q in manifest["preguntas"]:
        num = int(q["numero"])
        marked = set(marked_answers.get(num, []))
        pencil = pencil_mode_by_q.get(num, "2B")

        col = 0 if num <= 30 else 1
        row_in_col = (num - 1) % 30
        col_x = COL_0_X_MM if col == 0 else COL_1_X_MM
        cy_mm = GRID_TOP_MM + COL_HEADER_HEIGHT_MM + row_in_col * ROW_HEIGHT_MM + ROW_HEIGHT_MM / 2.0

        cv2.putText(
            img,
            f"{num}.",
            mm_pt(col_x + 14.0, cy_mm + 1.2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (45, 45, 45),
            1,
            cv2.LINE_AA,
        )

        for opt in q["opciones_disponibles"]:
            nx, ny = q["coordenadas_normalizadas"][opt]
            x_mm = ROI_X_MM + nx / SCALE_X
            y_mm = ROI_Y_MM + ny / SCALE_Y
            cx, cy = mm_pt(x_mm, y_mm)

            # Borde de burbuja (#222222) y letra impresa (#666666)
            cv2.circle(img, (cx, cy), r_px, (34, 34, 34), stroke_px, cv2.LINE_AA)
            cv2.putText(
                img,
                opt,
                (cx - int(round(0.32 * r_px)), cy + int(round(0.32 * r_px))),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (102, 102, 102),
                1,
                cv2.LINE_AA,
            )

            if opt in marked:
                # Simular relleno humano con lápiz HB (~0.38 oscuridad) o 2B (~0.75 oscuridad)
                fill_r = max(4, int(round(r_px * 0.86)))
                # Limitar cálculo a la ventana local del círculo
                y0 = max(0, cy - fill_r - 2)
                y1 = min(ph, cy + fill_r + 3)
                x0 = max(0, cx - fill_r - 2)
                x1 = min(pw, cx + fill_r + 3)
                ly, lx = np.ogrid[y0:y1, x0:x1]
                mask = ((lx - cx) ** 2 + (ly - cy) ** 2) <= (fill_r * fill_r)

                base_val = 152.0 if pencil == "HB" else 62.0
                grain = rng.normal(0.0, 14.0, size=(y1 - y0, x1 - x0))
                patch = img[y0:y1, x0:x1].astype(np.float32)
                target = np.clip(base_val + grain, 20.0, 210.0)
                for ch in range(3):
                    channel = patch[:, :, ch]
                    channel[mask] = np.minimum(channel[mask], target[mask])
                img[y0:y1, x0:x1] = patch.astype(np.uint8)

    # 5) Sombra artificial diagonal (simula sombra del teléfono bajo luz de techo)
    if add_shadow:
        yy, xx = np.mgrid[0:ph, 0:pw]
        diag = (xx / float(pw)) * 0.65 + (yy / float(ph)) * 0.55
        shadow_factor = np.where(diag > 0.52, 0.55, 1.0)
        shadow_factor = cv2.GaussianBlur(shadow_factor.astype(np.float32), (0, 0), sigmaX=25.0)
        img = np.clip(img.astype(np.float32) * shadow_factor[:, :, None], 0, 255).astype(np.uint8)

    # 6) Rotación de 90/180/270 grados
    if rotate_k_90 % 4 != 0:
        img = np.rot90(img, k=rotate_k_90 % 4).copy()

    # 7) Fondo oscuro de escritorio + inclinación perspectiva realista
    if perspective_desk:
        ch, cw = img.shape[:2]
        pad_w, pad_h = int(cw * 1.24), int(ch * 1.20)
        desk = np.full((pad_h, pad_w, 3), (45, 52, 60), dtype=np.uint8)
        src = np.array([[0, 0], [cw - 1, 0], [cw - 1, ch - 1], [0, ch - 1]], dtype=np.float32)
        dst = np.array(
            [
                [pad_w * 0.11, pad_h * 0.08],
                [pad_w * 0.89, pad_h * 0.11],
                [pad_w * 0.92, pad_h * 0.91],
                [pad_w * 0.08, pad_h * 0.88],
            ],
            dtype=np.float32,
        )
        m = cv2.getPerspectiveTransform(src, dst)
        warped_page = cv2.warpPerspective(img, m, (pad_w, pad_h), borderValue=(45, 52, 60))
        mask = np.any(warped_page != np.array([45, 52, 60], dtype=np.uint8), axis=2)
        desk[mask] = warped_page[mask]
        img = desk

    return img


class TestOMRReader(unittest.TestCase):
    def setUp(self) -> None:
        # 30 preguntas con cantidad mixta de opciones (2, 3, 4, 5)
        self.specs: list[tuple[int, int, list[str]]] = []
        self.expected_answers: dict[int, Optional[list[str]]] = {}
        self.pencil_modes: dict[int, str] = {}
        opt_counts = (2, 3, 4, 5)

        for q in range(1, 31):
            n_opts = opt_counts[(q - 1) % len(opt_counts)]
            opts = list(ALL_OPTIONS[:n_opts])
            if q % 7 == 0:
                ans: list[str] = []  # Sin responder -> None
            elif q in (4, 12, 20, 28) and n_opts >= 4:
                ans = ["A", "D"]  # Respuesta múltiple
            elif q == 5 and n_opts == 2:
                ans = ["A", "B"]  # Todas marcadas en fila de 2 opciones
            else:
                ans = [opts[(q - 1) % n_opts]]

            self.specs.append((q, n_opts, ans))
            self.expected_answers[q] = ans if ans else None
            self.pencil_modes[q] = "HB" if q % 2 == 0 else "2B"

        self.manifest = build_synthetic_manifest(self.specs, incluir_qr=False)

    def _marked_dict(self) -> dict[int, list[str]]:
        return {q: (ans if ans is not None else []) for q, ans in self.expected_answers.items()}

    def test_upright_no_qr_hb_and_2b_mixed_options(self) -> None:
        img = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
            draw_qr=False,
        )
        res = read_sheet(img, self.manifest, return_debug_image=True)
        self.assertTrue(res.valida, msg=f"Falló lectura válida: {res.motivo} {res.detalle}")
        self.assertEqual(res.total_preguntas, 30)
        self.assertIsNotNone(res.debug_image)
        self.assertEqual(res.debug_image.shape, (2000, 1500, 3))

        for r in res.respuestas:
            self.assertEqual(
                r.respuesta_detectada,
                self.expected_answers[r.numero],
                msg=f"Pregunta {r.numero}: puntajes={r.puntajes_burbujas}",
            )
            self.assertEqual(len(r.puntajes_burbujas), len(r.opciones_disponibles))

        self.assertIsNotNone(res.calificacion)
        self.assertEqual(res.calificacion.clave_fuente, "manifest")
        self.assertEqual(res.calificacion.preguntas_con_clave, 26)
        self.assertEqual(res.calificacion.correctas, 26)
        self.assertEqual(res.calificacion.sin_responder, 0)
        self.assertEqual(res.calificacion.incorrectas, 0)

    def test_rotations_90_180_270_with_perspective_and_phone_shadow(self) -> None:
        for k in (1, 2, 3):
            with self.subTest(rotation_90_steps=k):
                img = render_synthetic_sheet(
                    self.manifest,
                    self._marked_dict(),
                    pencil_mode_by_q=self.pencil_modes,
                    add_shadow=True,
                    rotate_k_90=k,
                    perspective_desk=True,
                    seed=100 + k,
                )
                res = read_sheet(img, self.manifest)
                self.assertTrue(res.valida, msg=f"Rotación {k*90}° falló: {res.motivo} {res.detalle}")
                for r in res.respuestas:
                    self.assertEqual(
                        r.respuesta_detectada,
                        self.expected_answers[r.numero],
                        msg=f"Rotación {k*90}° Q{r.numero}: puntajes={r.puntajes_burbujas}",
                    )

    def test_with_qr_finder_patterns_present(self) -> None:
        manifest_qr = build_synthetic_manifest(self.specs, incluir_qr=True)
        img = render_synthetic_sheet(
            manifest_qr,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
            draw_qr=True,
            perspective_desk=True,
        )
        res = read_sheet(img, manifest_qr)
        self.assertTrue(res.valida, msg=f"Falló con QR presente: {res.motivo} {res.detalle}")
        for r in res.respuestas:
            self.assertEqual(r.respuesta_detectada, self.expected_answers[r.numero])

    def test_external_answer_key_override(self) -> None:
        manifest_no_key = build_synthetic_manifest(
            [(q, n, []) for q, n, _ in self.specs],
            incluir_qr=False,
        )
        img = render_synthetic_sheet(
            manifest_no_key,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        # Clave externa para las 30 preguntas: Q1 espera "B" (incorrecta) y las 4 sin responder esperan "A"
        ext_key = {
            str(q): (["B"] if q == 1 else (ans if ans else ["A"]))
            for q, ans in self.expected_answers.items()
        }
        res = read_sheet(img, manifest_no_key, answer_key=ext_key)
        self.assertTrue(res.valida)
        self.assertIsNotNone(res.calificacion)
        self.assertEqual(res.calificacion.clave_fuente, "externa")
        self.assertEqual(res.calificacion.preguntas_con_clave, 30)
        self.assertEqual(res.calificacion.correctas, 25)
        self.assertEqual(res.calificacion.incorrectas, 1)
        self.assertEqual(res.calificacion.sin_responder, 4)

    def test_blurry_image_rejected(self) -> None:
        img = render_synthetic_sheet(self.manifest, self._marked_dict())
        blurry = cv2.GaussianBlur(img, (35, 35), sigmaX=12.0)
        res = read_sheet(blurry, self.manifest)
        self.assertFalse(res.valida)
        self.assertEqual(res.motivo, "imagen_borrosa")
        self.assertEqual(res.respuestas, [])
        self.assertIsNone(res.calificacion)

    def test_missing_fiducial_rejected(self) -> None:
        img = render_synthetic_sheet(self.manifest, self._marked_dict(), hide_corner="BR")
        res = read_sheet(img, self.manifest)
        self.assertFalse(res.valida)
        self.assertEqual(res.motivo, "marcadores_no_detectados")
        self.assertEqual(res.respuestas, [])

    def test_ambiguous_orientation_rejected(self) -> None:
        img = render_synthetic_sheet(self.manifest, self._marked_dict(), include_tl_hole=False)
        res = read_sheet(img, self.manifest)
        self.assertFalse(res.valida)
        self.assertEqual(res.motivo, "orientacion_ambigua")
        self.assertEqual(res.respuestas, [])

    def test_misaligned_grid_deformed_sheet_rejected(self) -> None:
        img = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        # Deforma únicamente la región interior de la cuadrícula dejando intactos los 4 fiduciales
        ph, pw = img.shape[:2]
        map_y, map_x = np.indices((ph, pw), dtype=np.float32)
        in_grid = (map_y >= 440) & (map_y <= ph - 200) & (map_x >= 180) & (map_x <= pw - 180)
        map_x[in_grid] -= 45.0
        map_y[in_grid] -= (28.0 * np.sin((map_x[in_grid] / float(pw)) * np.pi)).astype(np.float32)
        deformed = cv2.remap(img, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderValue=(248, 248, 248))

        res = read_sheet(deformed, self.manifest, return_debug_image=True)
        self.assertFalse(res.valida)
        self.assertEqual(res.motivo, "cuadricula_desalineada")
        self.assertEqual(res.respuestas, [])
        self.assertIsNone(res.calificacion)
        self.assertIn("validacion_cuadricula", res.metadatos)
        self.assertIsNotNone(res.debug_image)

    def test_misaligned_grid_without_bubbles_rejected(self) -> None:
        # Hoja nítida con burbujas en columna 2 (31..60), leída contra manifest de columna 1 (1..30)
        col2_specs = [(q + 30, 4, []) for q in range(1, 31)]
        col2_manifest = build_synthetic_manifest(col2_specs, incluir_qr=True)
        img_wrong_col = render_synthetic_sheet(col2_manifest, {}, draw_qr=True)
        res = read_sheet(img_wrong_col, self.manifest)
        self.assertFalse(res.valida)
        self.assertEqual(res.motivo, "cuadricula_desalineada")
        self.assertEqual(res.respuestas, [])
        self.assertIsNone(res.calificacion)

    def test_mild_paper_curl_passes_grid_validation(self) -> None:
        img = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        # Simula una curvatura suave del papel (hasta ~10 px en la zona inferior de la rejilla)
        ph, pw = img.shape[:2]
        map_y, map_x = np.indices((ph, pw), dtype=np.float32)
        curl_zone = (map_y >= 1000) & (map_y <= ph - 220) & (map_x >= 190) & (map_x <= pw - 190)
        progress = np.clip((map_y - 1000.0) / float(ph - 1220), 0.0, 1.0)
        map_y[curl_zone] -= (10.0 * (progress[curl_zone] ** 2)).astype(np.float32)
        curled = cv2.remap(img, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderValue=(248, 248, 248))

        res = read_sheet(curled, self.manifest)
        self.assertTrue(res.valida, msg=f"Falló hoja con curvatura suave: {res.motivo} {res.detalle}")
        self.assertIn("validacion_cuadricula", res.metadatos)
        self.assertGreaterEqual(res.metadatos["validacion_cuadricula"]["tasa_filas_alineadas"], 0.85)
        for r in res.respuestas:
            self.assertEqual(r.respuesta_detectada, self.expected_answers[r.numero])

    def test_heic_image_loaded_via_pillow_heif(self) -> None:
        from PIL import Image
        import pillow_heif

        pillow_heif.register_heif_opener()
        img_bgr = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        with tempfile.TemporaryDirectory() as tmpdir:
            heic_path = Path(tmpdir) / "muestra.heic"
            Image.fromarray(img_rgb).save(heic_path, format="HEIF", quality=90)
            res = read_sheet(heic_path, self.manifest)

        self.assertTrue(res.valida, msg=f"Falló lectura HEIC: {res.motivo} {res.detalle}")
        for r in res.respuestas:
            self.assertEqual(r.respuesta_detectada, self.expected_answers[r.numero])

    def test_corrupt_heic_file_rejected_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_heic = Path(tmpdir) / "corrupto.heic"
            bad_heic.write_bytes(b"not-a-valid-heic-file")
            res = read_sheet(bad_heic, self.manifest)

        self.assertFalse(res.valida)
        self.assertEqual(res.motivo, "formato_heic_no_soportado")
        self.assertEqual(res.respuestas, [])

    def test_patterned_background_with_many_dark_distractor_squares(self) -> None:
        sheet = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        sh, sw = sheet.shape[:2]
        pad_x, pad_y = 420, 420
        canvas = np.full((sh + 2 * pad_y, sw + 2 * pad_x, 3), 232, dtype=np.uint8)

        # Rellena el escritorio exterior con >32 cuadros oscuros distractores (más grandes y de tamaño similar al fiducial)
        sq_positions = []
        for x in range(30, sw + 2 * pad_x - 160, 210):
            sq_positions.append((x, 30, 125))
            sq_positions.append((x, sh + 2 * pad_y - 165, 130))
        for y in range(240, sh + 2 * pad_y - 240, 210):
            sq_positions.append((30, y, 120))
            sq_positions.append((sw + 2 * pad_x - 160, y, 128))
        for x, y, size in sq_positions:
            cv2.rectangle(canvas, (x, y), (x + size, y + size), (14, 14, 14), -1)

        canvas[pad_y : pad_y + sh, pad_x : pad_x + sw] = sheet

        res = read_sheet(canvas, self.manifest)
        self.assertTrue(res.valida, msg=f"Falló con fondo cuadriculado: {res.motivo} {res.detalle}")
        for r in res.respuestas:
            self.assertEqual(r.respuesta_detectada, self.expected_answers[r.numero])

    def test_binarization_continues_past_invalid_quartet_and_rejects_clipped(self) -> None:
        from unittest.mock import patch
        from omr_engine import fiducials as fid_mod

        sheet = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        sh, sw = sheet.shape[:2]

        # 1) Primera binarización devuelve un cuarteto sólido/espurio (sin hueco TL):
        #    no debe hacer break prematuro y debe resolver en la segunda binarización.
        spurious_coords = [
            (120, 120),
            (sw - 220, 120),
            (sw - 220, sh - 220),
            (120, sh - 220),
        ]
        spurious_cands = []
        for x, y in spurious_coords:
            s = 96
            cnt = np.array(
                [[[x, y]], [[x + s, y]], [[x + s, y + s]], [[x, y + s]]],
                dtype=np.int32,
            )
            quad = np.array(
                [[x, y], [x + s, y], [x + s, y + s], [x, y + s]],
                dtype=np.float32,
            )
            spurious_cands.append(
                fid_mod._Candidate(
                    contour=cnt,
                    center=np.array([x + s / 2.0, y + s / 2.0], dtype=np.float32),
                    area=float(s * s),
                    bbox=(x, y, s, s),
                    quad_pts=quad,
                    squareness=1.0,
                    contrast=160.0,
                    clipped=False,
                )
            )

        real_extract = fid_mod._extract_candidates
        call_count = {"n": 0}

        def fake_extract(binary, gray, config):
            call_count["n"] += 1
            if call_count["n"] == 1:
                return spurious_cands
            return real_extract(binary, gray, config)

        with patch.object(fid_mod, "_extract_candidates", side_effect=fake_extract):
            res = read_sheet(sheet, self.manifest)

        self.assertGreaterEqual(call_count["n"], 2)
        self.assertTrue(res.valida, msg=f"No continuó tras cuarteto espurio: {res.motivo} {res.detalle}")
        for r in res.respuestas:
            self.assertEqual(r.respuesta_detectada, self.expected_answers[r.numero])

        # 2) Si en todas las binarizaciones el cuarteto queda recortado en el borde -> hoja_fuera_de_encuadre
        px_per_mm = 8.0
        crop_x = int(round((PAGE_WIDTH_MM - QUIET_ZONE_MM - 2.0) * px_per_mm))
        cropped = sheet[:, :crop_x].copy()
        res_clipped = read_sheet(cropped, self.manifest)
        self.assertFalse(res_clipped.valida)
        self.assertEqual(res_clipped.motivo, "hoja_fuera_de_encuadre")
        self.assertEqual(res_clipped.respuestas, [])

    def test_roi_blur_rejected_despite_sharp_textured_background(self) -> None:
        sheet = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        # Desenfoca solo el contenido de la hoja, pero mantiene nitidez alrededor de fiduciales/fondo
        blurred_sheet = cv2.GaussianBlur(sheet, (21, 21), sigmaX=6.5)
        # Mantiene nítidos los 4 fiduciales para que detect_and_warp logre aplanar el ROI
        for fx, fy in (
            (QUIET_ZONE_MM, QUIET_ZONE_MM),
            (PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM, QUIET_ZONE_MM),
            (QUIET_ZONE_MM, PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM),
            (
                PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
                PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
            ),
        ):
            x0 = max(0, int(round((fx - 2.0) * 8.0)))
            y0 = max(0, int(round((fy - 2.0) * 8.0)))
            x1 = min(sheet.shape[1], int(round((fx + FIDUCIAL_SIZE_MM + 2.0) * 8.0)))
            y1 = min(sheet.shape[0], int(round((fy + FIDUCIAL_SIZE_MM + 2.0) * 8.0)))
            blurred_sheet[y0:y1, x0:x1] = sheet[y0:y1, x0:x1]

        sh, sw = blurred_sheet.shape[:2]
        pad = 260
        desk = np.full((sh + 2 * pad, sw + 2 * pad, 3), 240, dtype=np.uint8)
        # Fondo ajedrezado de alto contraste que eleva artificialmente la nitidez global
        for y in range(0, desk.shape[0], 40):
            for x in range(0, desk.shape[1], 40):
                if ((x // 40) + (y // 40)) % 2 == 0:
                    cv2.rectangle(desk, (x, y), (x + 28, y + 28), (20, 20, 20), -1)
        desk[pad : pad + sh, pad : pad + sw] = blurred_sheet

        res = read_sheet(desk, self.manifest)
        self.assertFalse(res.valida)
        self.assertEqual(res.motivo, "imagen_borrosa")
        self.assertIn("calidad_roi", res.metadatos)
        self.assertEqual(res.respuestas, [])

    def test_dynamic_column_grouping_non_30_layout(self) -> None:
        # Layout de 3 columnas x 10 filas (1..10, 11..20, 21..30) para validar agrupación dinámica por X
        px_per_mm = 8.0
        pw = int(round(PAGE_WIDTH_MM * px_per_mm))
        ph = int(round(PAGE_HEIGHT_MM * px_per_mm))
        img = np.full((ph, pw, 3), 248, dtype=np.uint8)

        def mm_pt(x_mm: float, y_mm: float) -> tuple[int, int]:
            return int(round(x_mm * px_per_mm)), int(round(y_mm * px_per_mm))

        fid_rects = {
            "TL": (QUIET_ZONE_MM, QUIET_ZONE_MM),
            "TR": (PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM, QUIET_ZONE_MM),
            "BL": (QUIET_ZONE_MM, PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM),
            "BR": (
                PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
                PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
            ),
        }
        for cid, (fx, fy) in fid_rects.items():
            cv2.rectangle(img, mm_pt(fx, fy), mm_pt(fx + FIDUCIAL_SIZE_MM, fy + FIDUCIAL_SIZE_MM), (16, 16, 16), -1)
            if cid == "TL":
                off = (FIDUCIAL_SIZE_MM - TL_HOLE_SIZE_MM) / 2.0
                cv2.rectangle(
                    img,
                    mm_pt(fx + off, fy + off),
                    mm_pt(fx + off + TL_HOLE_SIZE_MM, fy + off + TL_HOLE_SIZE_MM),
                    (248, 248, 248),
                    -1,
                )

        col_first_x_mm = (38.0, 92.0, 146.0)
        preguntas = []
        expected: dict[int, list[str]] = {}
        r_px = int(round(BUBBLE_RADIUS_MM * px_per_mm))
        stroke_px = max(2, int(round(0.42 * px_per_mm)))

        for num in range(1, 31):
            col = (num - 1) // 10
            row = (num - 1) % 10
            cy_mm = 70.0 + row * 12.0
            ans = ["A"] if num % 2 == 1 else ["B"]
            expected[num] = ans
            coords = {}
            for idx, opt in enumerate(("A", "B")):
                cx_mm = col_first_x_mm[col] + idx * BUBBLE_SPACING_MM
                coords[opt] = _mm_to_norm(cx_mm, cy_mm)
                cx, cy = mm_pt(cx_mm, cy_mm)
                cv2.circle(img, (cx, cy), r_px, (34, 34, 34), stroke_px, cv2.LINE_AA)
                cv2.putText(
                    img,
                    opt,
                    (cx - int(round(0.32 * r_px)), cy + int(round(0.32 * r_px))),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (102, 102, 102),
                    1,
                    cv2.LINE_AA,
                )
                if opt in ans:
                    cv2.circle(img, (cx, cy), max(4, int(round(r_px * 0.85))), (75, 75, 75), -1, cv2.LINE_AA)

            preguntas.append(
                {
                    "numero": num,
                    "opciones_disponibles": ["A", "B"],
                    "respuestas_correctas": ans,
                    "coordenadas_normalizadas": coords,
                }
            )

        manifest_3col = {
            "metadatos": {"titulo": "Layout 3x10", "incluir_qr": False},
            "canvas_normalizado": {"width": CANVAS_W, "height": CANVAS_H},
            "radio_burbuja_px": self.manifest["radio_burbuja_px"],
            "total_preguntas": 30,
            "preguntas": preguntas,
        }

        res = read_sheet(img, manifest_3col)
        self.assertTrue(res.valida, msg=f"Falló layout 3x10: {res.motivo} {res.detalle}")
        self.assertEqual([r.numero for r in res.respuestas], list(range(1, 31)))
        for r in res.respuestas:
            self.assertEqual(r.respuesta_detectada, expected[r.numero])

    def test_dynamic_geometry_derived_from_manifest(self) -> None:
        from omr_engine.manifest import load_manifest

        # 1) Sin bloque geometria -> respaldo Carta por defecto
        man_default = load_manifest(
            {
                "canvas_normalizado": {"width": CANVAS_W, "height": CANVAS_H},
                "radio_burbuja_px": 18.27,
                "total_preguntas": 1,
                "preguntas": [self.manifest["preguntas"][0]],
            }
        )
        self.assertEqual(man_default["geometria_fiduciales"]["fuente"], "default_letter")
        self.assertAlmostEqual(
            man_default["geometria_fiduciales"]["expected_roi_aspect"],
            183.9 / 247.4,
            places=5,
        )

        # 2) Formato personalizado tipo A4 (210x297 mm, fiduciales 10x10 mm -> ROI 180x267 mm)
        a4_w, a4_h, fid_s, q_zone = 210.0, 297.0, 10.0, 10.0
        roi_x, roi_y = q_zone + fid_s / 2.0, q_zone + fid_s / 2.0
        roi_w, roi_h = a4_w - 2 * roi_x, a4_h - 2 * roi_y  # 180 x 267
        sx, sy = CANVAS_W / roi_w, CANVAS_H / roi_h

        px_per_mm = 8.0
        img = np.full(
            (int(round(a4_h * px_per_mm)), int(round(a4_w * px_per_mm)), 3),
            248,
            dtype=np.uint8,
        )

        def a4_pt(x_mm: float, y_mm: float) -> tuple[int, int]:
            return int(round(x_mm * px_per_mm)), int(round(y_mm * px_per_mm))

        a4_fids = {
            "TL": (q_zone, q_zone),
            "TR": (a4_w - q_zone - fid_s, q_zone),
            "BL": (q_zone, a4_h - q_zone - fid_s),
            "BR": (a4_w - q_zone - fid_s, a4_h - q_zone - fid_s),
        }
        for cid, (fx, fy) in a4_fids.items():
            cv2.rectangle(img, a4_pt(fx, fy), a4_pt(fx + fid_s, fy + fid_s), (16, 16, 16), -1)
            if cid == "TL":
                hole = 4.2
                off = (fid_s - hole) / 2.0
                cv2.rectangle(
                    img,
                    a4_pt(fx + off, fy + off),
                    a4_pt(fx + off + hole, fy + off + hole),
                    (248, 248, 248),
                    -1,
                )

        preguntas = []
        r_px = int(round(2.25 * px_per_mm))
        for num in range(1, 6):
            cy_mm = 70.0 + (num - 1) * 14.0
            coords = {}
            for idx, opt in enumerate(("A", "B", "C", "D")):
                cx_mm = 45.0 + idx * 9.0
                coords[opt] = [round((cx_mm - roi_x) * sx, 2), round((cy_mm - roi_y) * sy, 2)]
                cx, cy = a4_pt(cx_mm, cy_mm)
                cv2.circle(img, (cx, cy), r_px, (34, 34, 34), 3, cv2.LINE_AA)
                cv2.putText(
                    img,
                    opt,
                    (cx - int(round(0.32 * r_px)), cy + int(round(0.32 * r_px))),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (102, 102, 102),
                    1,
                    cv2.LINE_AA,
                )
                if opt == "B":
                    cv2.circle(img, (cx, cy), max(4, int(round(r_px * 0.85))), (70, 70, 70), -1, cv2.LINE_AA)
            preguntas.append(
                {
                    "numero": num,
                    "opciones_disponibles": ["A", "B", "C", "D"],
                    "respuestas_correctas": ["B"],
                    "coordenadas_normalizadas": coords,
                }
            )

        manifest_a4 = {
            "metadatos": {"titulo": "Hoja A4", "incluir_qr": False},
            "canvas_normalizado": {"width": CANVAS_W, "height": CANVAS_H},
            "radio_burbuja_px": round(2.25 * (sx + sy) / 2.0, 2),
            "total_preguntas": 5,
            "geometria": {
                "roi_mm": {"x": roi_x, "y": roi_y, "width": roi_w, "height": roi_h},
                "fiduciales_mm": {
                    cid: {"rect_mm": {"x": fx, "y": fy, "width": fid_s, "height": fid_s}}
                    for cid, (fx, fy) in a4_fids.items()
                },
            },
            "preguntas": preguntas,
        }
        parsed_a4 = load_manifest(manifest_a4)
        self.assertEqual(parsed_a4["geometria_fiduciales"]["fuente"], "manifest")
        self.assertAlmostEqual(
            parsed_a4["geometria_fiduciales"]["expected_roi_aspect"],
            roi_w / roi_h,
            places=5,
        )
        self.assertAlmostEqual(
            parsed_a4["geometria_fiduciales"]["ideal_marker_to_quad_ratio"],
            (fid_s * fid_s) / (roi_w * roi_h),
            places=6,
        )

        res = read_sheet(img, manifest_a4)
        self.assertTrue(res.valida, msg=f"Falló hoja A4 dinámica: {res.motivo} {res.detalle}")
        for r in res.respuestas:
            self.assertEqual(r.respuesta_detectada, ["B"])

    def test_cli_end_to_end_outputs(self) -> None:
        img = render_synthetic_sheet(
            self.manifest,
            self._marked_dict(),
            pencil_mode_by_q=self.pencil_modes,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            img_path = tmp / "hoja_prueba.png"
            manifest_path = tmp / "layout_manifest.json"
            out_dir = tmp / "salida"

            cv2.imwrite(str(img_path), img)
            manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(READER_ROOT / "reader.py"),
                    "--image",
                    str(img_path),
                    "--manifest",
                    str(manifest_path),
                    "--output-dir",
                    str(out_dir),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            self.assertIn("Respuestas circuladas:", proc.stdout)
            self.assertIn("1 A\n", proc.stdout)
            self.assertIn("4 A,D\n", proc.stdout)
            self.assertIn("7 -\n", proc.stdout)

            json_out = out_dir / "hoja_prueba_omr.json"
            txt_out = out_dir / "hoja_prueba_omr.txt"
            debug_out = out_dir / "debug_overlay.png"

            self.assertTrue(json_out.is_file())
            self.assertTrue(txt_out.is_file())
            self.assertTrue(debug_out.is_file())

            txt_content = txt_out.read_text(encoding="utf-8")
            self.assertIn("RESUMEN SIMPLE (CIRCULADAS)", txt_content)
            self.assertIn("\n1 A\n", txt_content)

            payload = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(payload["valida"])
            self.assertEqual(payload["total_preguntas"], 30)
            self.assertEqual(len(payload["respuestas"]), 30)

            debug_img = cv2.imread(str(debug_out))
            self.assertIsNotNone(debug_img)
            self.assertEqual(debug_img.shape, (2000, 1500, 3))

            proc_simple = subprocess.run(
                [
                    sys.executable,
                    str(READER_ROOT / "reader.py"),
                    "--image",
                    str(img_path),
                    "--manifest",
                    str(manifest_path),
                    "--output-dir",
                    str(out_dir),
                    "--simple",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_simple.returncode, 0, msg=proc_simple.stdout + proc_simple.stderr)
            simple_lines = proc_simple.stdout.strip().splitlines()
            self.assertEqual(len(simple_lines), 30)
            expected_lines = [
                f"{q} {','.join(self.expected_answers[q]) if self.expected_answers[q] else '-'}"
                for q in range(1, 31)
            ]
            self.assertEqual(simple_lines, expected_lines)


if __name__ == "__main__":
    unittest.main()
