/**
 * Tipos base para el módulo Diseñador y Generador de Hojas de Respuestas (OMR).
 */

export type OptionLetter = 'A' | 'B' | 'C' | 'D' | 'E';

export type OptionCount = 2 | 3 | 4 | 5;

export type FiducialCorner = 'TL' | 'TR' | 'BL' | 'BR';

/** Configuración individual de cada reactivo (pregunta 1..N). */
export interface QuestionConfig {
  numero: number;
  numOpciones: OptionCount;
  respuestasCorrectas: OptionLetter[];
}

/** Configuración completa del examen diseñada por el docente. */
export interface ExamConfig {
  titulo: string;
  tipoExamen: string;
  grado: string;
  seccion: string;
  fecha: string;
  totalPreguntas: number;
  opcionesPorDefecto: OptionCount;
  modoCalibracion: boolean;
  incluirQr: boolean;
  preguntas: QuestionConfig[];
}

/** Rectángulo geométrico expresado en milímetros físicos sobre la hoja Carta. */
export interface RectMm {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Rectángulo proyectado sobre el lienzo normalizado 1500x2000 px. */
export interface RectPx {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Especificación de cada marcador fiducial en las 4 esquinas. */
export interface FiducialSpec {
  id: FiducialCorner;
  tipo: 'marco_hueco_orientacion' | 'cuadrado_solido';
  rectMm: RectMm;
  centerMm: [number, number];
  centerPx: [number, number];
  innerHoleMm?: RectMm;
}

/** Geometría calculada de una burbuja individual (en mm físicos y px normalizados). */
export interface BubbleGeometry {
  letra: OptionLetter;
  cxMm: number;
  cyMm: number;
  radiusMm: number;
  xPx: number;
  yPx: number;
}

/** Geometría calculada de una fila de pregunta activa en la cuadrícula. */
export interface QuestionRowGeometry {
  numero: number;
  columna: 0 | 1;
  filaEnColumna: number; // 0..29
  rowTopMm: number;
  rowHeightMm: number;
  numberRightXMm: number;
  centerYMm: number;
  opcionesDisponibles: OptionLetter[];
  respuestasCorrectas: OptionLetter[];
  burbujas: BubbleGeometry[];
}

/** Geometría maestra única compartida por la vista previa SVG, PDF vectorial y layout_manifest.json. */
export interface SheetGeometry {
  pageMm: { width: number; height: number };
  quietZoneMm: number;
  roiMm: RectMm;
  canvasPx: { width: number; height: number };
  scalePxPerMm: { x: number; y: number };
  bubbleRadiusMm: number;
  bubbleRadiusPx: number;
  bubbleRadiusXyPx: { rx: number; ry: number };
  fiducials: Record<FiducialCorner, FiducialSpec>;
  headerMm: RectMm;
  headerInfoBoxMm: RectMm;
  headerNorm: RectPx;
  dividerYMm: number;
  qrBoxMm: RectMm;
  qrQuietBoxMm: RectMm;
  qrNorm: RectPx;
  qrQuietNorm: RectPx;
  gridMm: RectMm;
  gridNorm: RectPx;
  columns: [
    {
      index: 0;
      xMm: number;
      widthMm: number;
      numberRightXMm: number;
      firstBubbleCenterXMm: number;
    },
    {
      index: 1;
      xMm: number;
      widthMm: number;
      numberRightXMm: number;
      firstBubbleCenterXMm: number;
    },
  ];
  colHeaderHeightMm: number;
  rowHeightMm: number;
  questions: QuestionRowGeometry[];
}

/** Representación de una pregunta en layout_manifest.json. */
export interface ManifestQuestionEntry {
  numero: number;
  opciones_disponibles: OptionLetter[];
  respuestas_correctas: OptionLetter[];
  coordenadas_normalizadas: Record<string, [number, number]>;
}

/** Esquema oficial exportado en layout_manifest.json para el motor Python + OpenCV. */
export interface LayoutManifest {
  metadatos: {
    titulo: string;
    tipo_examen: string;
    grado: string;
    seccion: string;
    fecha: string;
    modo_calibracion: boolean;
    incluir_qr: boolean;
    qr_contenido: string;
    version_esquema: string;
    generado_en: string;
  };
  canvas_normalizado: {
    width: number;
    height: number;
  };
  radio_burbuja_px: number;
  total_preguntas: number;
  geometria: {
    formato_hoja: 'LETTER';
    hoja_mm: { width: number; height: number };
    margen_seguridad_mm: number;
    referencia_roi: 'centros_fiduciales';
    roi_mm: RectMm;
    escala_px_por_mm: { x: number; y: number };
    radio_burbuja_mm: number;
    radio_burbuja_xy_px: { rx: number; ry: number };
    espaciado_burbujas_mm: number;
    fiduciales_mm: Record<
      FiducialCorner,
      {
        tipo: 'marco_hueco_orientacion' | 'cuadrado_solido';
        rect_mm: RectMm;
        centro_mm: [number, number];
        hueco_blanco_mm?: RectMm;
      }
    >;
    encabezado_normalizado: RectPx;
    qr_normalizado: RectPx;
    cuadricula_normalizada: RectPx;
  };
  preguntas: ManifestQuestionEntry[];
}
