import { BUBBLE_SPACING_MM } from './omrConstants';
import { rectMmToNormalized } from './omrGeometry';
import type {
  ExamConfig,
  FiducialCorner,
  LayoutManifest,
  ManifestQuestionEntry,
  SheetGeometry,
} from '../types/omr';

/**
 * Genera el objeto layout_manifest.json con todas las coordenadas proyectadas
 * sobre el lienzo normalizado 1500 x 2000 px para el motor lector en Python + OpenCV.
 */
export function generateLayoutManifest(
  config: ExamConfig,
  geometry: SheetGeometry,
  qrPayload: string,
): LayoutManifest {
  const fiducialesMm = (['TL', 'TR', 'BL', 'BR'] as FiducialCorner[]).reduce(
    (acc, key) => {
      const f = geometry.fiducials[key];
      acc[key] = {
        tipo: f.tipo,
        rect_mm: f.rectMm,
        centro_mm: f.centerMm,
        ...(f.innerHoleMm ? { hueco_blanco_mm: f.innerHoleMm } : {}),
      };
      return acc;
    },
    {} as LayoutManifest['geometria']['fiduciales_mm'],
  );

  const preguntas: ManifestQuestionEntry[] = geometry.questions.map((q) => {
    const coordenadas_normalizadas: Record<string, [number, number]> = {};
    for (const bubble of q.burbujas) {
      coordenadas_normalizadas[bubble.letra] = [bubble.xPx, bubble.yPx];
    }

    return {
      numero: q.numero,
      opciones_disponibles: [...q.opcionesDisponibles],
      respuestas_correctas: [...q.respuestasCorrectas],
      coordenadas_normalizadas,
    };
  });

  return {
    metadatos: {
      titulo: config.titulo.trim() || 'Examen sin título',
      tipo_examen: config.tipoExamen.trim() || 'Evaluación',
      grado: config.grado.trim(),
      seccion: config.seccion.trim(),
      fecha: config.fecha.trim(),
      modo_calibracion: config.modoCalibracion,
      incluir_qr: config.incluirQr,
      qr_contenido: config.incluirQr ? qrPayload : '',
      version_esquema: '1.0.0',
      generado_en: new Date().toISOString(),
    },
    canvas_normalizado: {
      width: geometry.canvasPx.width,
      height: geometry.canvasPx.height,
    },
    radio_burbuja_px: geometry.bubbleRadiusPx,
    total_preguntas: geometry.questions.length,
    geometria: {
      formato_hoja: 'LETTER',
      hoja_mm: geometry.pageMm,
      margen_seguridad_mm: geometry.quietZoneMm,
      referencia_roi: 'centros_fiduciales',
      roi_mm: geometry.roiMm,
      escala_px_por_mm: geometry.scalePxPerMm,
      radio_burbuja_mm: geometry.bubbleRadiusMm,
      radio_burbuja_xy_px: geometry.bubbleRadiusXyPx,
      espaciado_burbujas_mm: BUBBLE_SPACING_MM,
      fiduciales_mm: fiducialesMm,
      encabezado_normalizado: rectMmToNormalized(geometry.headerMm),
      qr_normalizado: geometry.qrNorm,
      cuadricula_normalizada: geometry.gridNorm,
    },
    preguntas,
  };
}

/** Construye un nombre de archivo limpio a partir del título del examen. */
export function buildSafeFilenamePrefix(titulo: string, modoCalibracion: boolean): string {
  const base = (titulo || 'examen_omr')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 48);

  const prefix = base || 'examen_omr';
  return modoCalibracion ? `${prefix}_calibracion` : prefix;
}

/** Dispara la descarga directa del archivo layout_manifest.json en el navegador. */
export function downloadManifestJson(
  manifest: LayoutManifest,
  filename = 'layout_manifest.json',
): void {
  const jsonStr = JSON.stringify(manifest, null, 2);
  const blob = new Blob([jsonStr], { type: 'application/json;charset=utf-8' });
  const url = URL.createObjectURL(blob);

  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
