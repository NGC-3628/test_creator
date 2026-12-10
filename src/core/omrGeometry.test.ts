import { describe, expect, it } from 'vitest';
import { generateLayoutManifest } from './manifestGenerator';
import {
  BUBBLE_DIAMETER_MM,
  BUBBLE_RADIUS_MM,
  BUBBLE_SPACING_MM,
  CANVAS_HEIGHT_PX,
  CANVAS_WIDTH_PX,
  FIDUCIAL_SIZE_MM,
  MAX_QUESTIONS,
  PAGE_HEIGHT_MM,
  PAGE_WIDTH_MM,
  QR_SIZE_MM,
  QUIET_ZONE_MM,
  TL_HOLE_SIZE_MM,
} from './omrConstants';
import {
  computeSheetGeometry,
  mmToNormalized,
  normalizedToMm,
} from './omrGeometry';
import { buildSheetPdf } from './pdfGenerator';
import { generateQrMatrix } from './qrMatrix';
import type { ExamConfig, OptionCount, QuestionConfig } from '../types/omr';

function makeConfig(overrides: Partial<ExamConfig> = {}): ExamConfig {
  const totalPreguntas = overrides.totalPreguntas ?? 30;
  const opcionesPorDefecto: OptionCount = overrides.opcionesPorDefecto ?? 4;

  const preguntas: QuestionConfig[] = Array.from({ length: MAX_QUESTIONS }, (_, i) => ({
    numero: i + 1,
    numOpciones: opcionesPorDefecto,
    respuestasCorrectas: i === 0 ? ['A', 'C'] : i === 1 ? ['B'] : [],
  }));

  return {
    titulo: 'Examen de Prueba OMR',
    tipoExamen: 'Parcial',
    grado: '3°',
    seccion: 'B',
    fecha: '2026-12-05',
    totalPreguntas,
    opcionesPorDefecto,
    modoCalibracion: false,
    incluirQr: true,
    preguntas,
    ...overrides,
  };
}

describe('Geometría OMR y Marcadores Fiduciales', () => {
  it('cumple dimensiones Carta (215.9 x 279.4 mm), margen 10 mm y 4 fiduciales exactos', () => {
    const geom = computeSheetGeometry(makeConfig());

    expect(geom.pageMm.width).toBe(215.9);
    expect(geom.pageMm.height).toBe(279.4);
    expect(geom.quietZoneMm).toBe(10.0);

    const { TL, TR, BL, BR } = geom.fiducials;
    expect(TL.tipo).toBe('marco_hueco_orientacion');
    expect(TR.tipo).toBe('cuadrado_solido');
    expect(BL.tipo).toBe('cuadrado_solido');
    expect(BR.tipo).toBe('cuadrado_solido');

    // Márgenes de seguridad exactos de 10 mm respecto a los 4 bordes físicos
    expect(TL.rectMm).toEqual({ x: 10, y: 10, width: FIDUCIAL_SIZE_MM, height: FIDUCIAL_SIZE_MM });
    expect(TR.rectMm.x).toBeCloseTo(PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM, 5);
    expect(TR.rectMm.y).toBe(10);
    expect(BL.rectMm.x).toBe(10);
    expect(BL.rectMm.y).toBeCloseTo(PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM, 5);
    expect(BR.rectMm.x).toBeCloseTo(PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM, 5);
    expect(BR.rectMm.y).toBeCloseTo(PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM, 5);

    // Hueco blanco interior centrado de 5x5 mm en esquina Superior Izquierda (TL)
    expect(TL.innerHoleMm).toBeDefined();
    expect(TL.innerHoleMm?.width).toBe(TL_HOLE_SIZE_MM);
    expect(TL.innerHoleMm?.height).toBe(TL_HOLE_SIZE_MM);
    const holeCenterX = (TL.innerHoleMm?.x ?? 0) + TL_HOLE_SIZE_MM / 2;
    const holeCenterY = (TL.innerHoleMm?.y ?? 0) + TL_HOLE_SIZE_MM / 2;
    expect(holeCenterX).toBeCloseTo(TL.centerMm[0], 5);
    expect(holeCenterY).toBeCloseTo(TL.centerMm[1], 5);
  });

  it('proyecta los 4 centros fiduciales exactamente a las esquinas del lienzo 1500 x 2000 px', () => {
    const geom = computeSheetGeometry(makeConfig());
    expect(geom.canvasPx).toEqual({ width: CANVAS_WIDTH_PX, height: CANVAS_HEIGHT_PX });

    expect(geom.fiducials.TL.centerPx).toEqual([0, 0]);
    expect(geom.fiducials.TR.centerPx).toEqual([1500, 0]);
    expect(geom.fiducials.BL.centerPx).toEqual([0, 2000]);
    expect(geom.fiducials.BR.centerPx).toEqual([1500, 2000]);
  });

  it('mantiene Encabezado en Y: 0%-16% del ROI y Cuadrícula en Y: 18%-97% del ROI', () => {
    const geom = computeSheetGeometry(makeConfig({ totalPreguntas: 60 }));

    const headerStartPct = (geom.headerMm.y - geom.roiMm.y) / geom.roiMm.height;
    const headerEndPct =
      (geom.headerMm.y + geom.headerMm.height - geom.roiMm.y) / geom.roiMm.height;
    expect(headerStartPct).toBeCloseTo(0.0, 4);
    expect(headerEndPct).toBeCloseTo(0.16, 4);

    const gridStartPct = (geom.gridMm.y - geom.roiMm.y) / geom.roiMm.height;
    const gridEndPct = (geom.gridMm.y + geom.gridMm.height - geom.roiMm.y) / geom.roiMm.height;
    expect(gridStartPct).toBeCloseTo(0.18, 4);
    expect(gridEndPct).toBeCloseTo(0.97, 4);

    // QR de 28x28 mm dentro de la franja del encabezado
    expect(geom.qrBoxMm.width).toBe(QR_SIZE_MM);
    expect(geom.qrBoxMm.height).toBe(QR_SIZE_MM);
    expect(geom.qrQuietBoxMm.y).toBeGreaterThanOrEqual(geom.headerMm.y);
    expect(geom.qrQuietBoxMm.y + geom.qrQuietBoxMm.height).toBeLessThanOrEqual(
      geom.headerMm.y + geom.headerMm.height,
    );
  });

  it('garantiza desplazamiento cero (Δ = 0) al activar/desactivar QR o Modo Calibración', () => {
    const geomWithQr = computeSheetGeometry(
      makeConfig({ totalPreguntas: 35, incluirQr: true, modoCalibracion: false }),
    );
    const geomNoQrCal = computeSheetGeometry(
      makeConfig({ totalPreguntas: 35, incluirQr: false, modoCalibracion: true }),
    );

    expect(geomNoQrCal.qrBoxMm).toEqual(geomWithQr.qrBoxMm);
    expect(geomNoQrCal.gridMm).toEqual(geomWithQr.gridMm);
    expect(geomNoQrCal.questions).toEqual(geomWithQr.questions);
  });

  it('ubica cada pregunta en posición fija 2x30 independientemente de N y respeta 7.5 mm / Ø 4.5 mm', () => {
    const geom25 = computeSheetGeometry(makeConfig({ totalPreguntas: 25, opcionesPorDefecto: 5 }));
    const geom60 = computeSheetGeometry(makeConfig({ totalPreguntas: 60, opcionesPorDefecto: 5 }));

    expect(geom25.questions).toHaveLength(25);
    expect(geom60.questions).toHaveLength(60);

    // Preguntas 1..25 conservan coordenadas idénticas en N=25 y N=60
    for (let i = 0; i < 25; i++) {
      expect(geom25.questions[i].burbujas).toEqual(geom60.questions[i].burbujas);
    }

    // Columna 1 = 1..30, Columna 2 = 31..60
    expect(geom60.questions[0].columna).toBe(0);
    expect(geom60.questions[29].columna).toBe(0);
    expect(geom60.questions[30].columna).toBe(1);
    expect(geom60.questions[59].columna).toBe(1);

    // Separación uniforme entre centros de burbujas (7.5 mm) y diámetro 4.5 mm
    const bubbles = geom60.questions[0].burbujas;
    expect(bubbles).toHaveLength(5);
    for (let b = 0; b < bubbles.length; b++) {
      expect(bubbles[b].radiusMm * 2).toBe(BUBBLE_DIAMETER_MM);
      expect(bubbles[b].radiusMm).toBe(BUBBLE_RADIUS_MM);
      if (b > 0) {
        expect(bubbles[b].cxMm - bubbles[b - 1].cxMm).toBeCloseTo(BUBBLE_SPACING_MM, 5);
        expect(bubbles[b].cyMm).toBe(bubbles[b - 1].cyMm);
      }
    }
  });

  it('mantiene error de redondeo ida y vuelta (< 0.01 mm) en transformación normalizada', () => {
    const geom = computeSheetGeometry(makeConfig({ totalPreguntas: 60, opcionesPorDefecto: 5 }));
    for (const q of geom.questions) {
      for (const b of q.burbujas) {
        const [xPx, yPx] = mmToNormalized(b.cxMm, b.cyMm);
        expect(xPx).toBe(b.xPx);
        expect(yPx).toBe(b.yPx);

        const [roundTripX, roundTripY] = normalizedToMm(xPx, yPx);
        expect(Math.abs(roundTripX - b.cxMm)).toBeLessThan(0.01);
        expect(Math.abs(roundTripY - b.cyMm)).toBeLessThan(0.01);
      }
    }
  });
});

describe('Manifiesto JSON, QR Vectorial y Generador PDF', () => {
  it('exporta layout_manifest.json con opciones individuales, multi-selección y esquema exacto', () => {
    const cfg = makeConfig({ totalPreguntas: 3, opcionesPorDefecto: 4 });
    cfg.preguntas[0] = { numero: 1, numOpciones: 2, respuestasCorrectas: ['A', 'B'] };
    cfg.preguntas[1] = { numero: 2, numOpciones: 5, respuestasCorrectas: ['A', 'D', 'E'] };
    cfg.preguntas[2] = { numero: 3, numOpciones: 3, respuestasCorrectas: ['C'] };

    const geom = computeSheetGeometry(cfg);
    const qr = generateQrMatrix(cfg);
    const manifest = generateLayoutManifest(cfg, geom, qr.payload);

    expect(manifest.canvas_normalizado).toEqual({ width: 1500, height: 2000 });
    expect(manifest.radio_burbuja_px).toBeGreaterThan(17);
    expect(manifest.radio_burbuja_px).toBeLessThan(20);
    expect(manifest.total_preguntas).toBe(3);
    expect(manifest.preguntas).toHaveLength(3);

    expect(manifest.preguntas[0].opciones_disponibles).toEqual(['A', 'B']);
    expect(manifest.preguntas[0].respuestas_correctas).toEqual(['A', 'B']);
    expect(Object.keys(manifest.preguntas[0].coordenadas_normalizadas)).toEqual(['A', 'B']);

    expect(manifest.preguntas[1].opciones_disponibles).toEqual(['A', 'B', 'C', 'D', 'E']);
    expect(manifest.preguntas[1].respuestas_correctas).toEqual(['A', 'D', 'E']);
    expect(Object.keys(manifest.preguntas[1].coordenadas_normalizadas)).toEqual([
      'A',
      'B',
      'C',
      'D',
      'E',
    ]);
  });

  it('genera matriz QR cuadrada determinista y PDF vectorial tamaño Carta válido', () => {
    const cfg = makeConfig({ totalPreguntas: 29, modoCalibracion: true, incluirQr: true });
    const geom = computeSheetGeometry(cfg);
    const qr = generateQrMatrix(cfg);

    expect(qr.size).toBeGreaterThanOrEqual(21);
    expect(qr.modules).toHaveLength(qr.size);
    expect(qr.modules[0]).toHaveLength(qr.size);

    const doc = buildSheetPdf(cfg, geom);
    const pdfOutput = doc.output('arraybuffer');
    const header = new TextDecoder().decode(new Uint8Array(pdfOutput).slice(0, 5));
    expect(header).toBe('%PDF-');
    expect(doc.internal.pageSize.getWidth()).toBeCloseTo(215.9, 1);
    expect(doc.internal.pageSize.getHeight()).toBeCloseTo(279.4, 1);
  });
});
