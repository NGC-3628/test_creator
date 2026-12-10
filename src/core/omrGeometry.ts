import {
  ALL_OPTIONS,
  BUBBLE_RADIUS_MM,
  BUBBLE_SPACING_MM,
  CANVAS_HEIGHT_PX,
  CANVAS_WIDTH_PX,
  COL_0_X_MM,
  COL_1_X_MM,
  COL_FIRST_BUBBLE_OFFSET_MM,
  COL_HEADER_HEIGHT_MM,
  COL_NUMBER_OFFSET_MM,
  COL_WIDTH_MM,
  CONTENT_LEFT_MM,
  CONTENT_WIDTH_MM,
  DIVIDER_Y_MM,
  FIDUCIAL_BL_CENTER_Y_MM,
  FIDUCIAL_SIZE_MM,
  FIDUCIAL_TL_CENTER_X_MM,
  FIDUCIAL_TL_CENTER_Y_MM,
  FIDUCIAL_TR_CENTER_X_MM,
  GRID_HEIGHT_MM,
  GRID_TOP_MM,
  HEADER_HEIGHT_MM,
  HEADER_INFO_WIDTH_MM,
  HEADER_TOP_MM,
  MAX_QUESTIONS,
  PAGE_HEIGHT_MM,
  PAGE_WIDTH_MM,
  QR_QUIET_MARGIN_MM,
  QR_SIZE_MM,
  QR_X_MM,
  QR_Y_MM,
  QUIET_ZONE_MM,
  ROI_HEIGHT_MM,
  ROI_WIDTH_MM,
  ROI_X_MM,
  ROI_Y_MM,
  ROW_HEIGHT_MM,
  ROWS_PER_COLUMN,
  SCALE_X_PX_PER_MM,
  SCALE_Y_PX_PER_MM,
  TL_HOLE_SIZE_MM,
} from './omrConstants';
import type {
  BubbleGeometry,
  ExamConfig,
  FiducialCorner,
  FiducialSpec,
  OptionCount,
  OptionLetter,
  QuestionConfig,
  QuestionRowGeometry,
  RectMm,
  RectPx,
  SheetGeometry,
} from '../types/omr';

/** Redondea a 2 decimales para estabilidad numérica en el manifiesto JSON. */
export function round2(value: number): number {
  return Math.round(value * 100) / 100;
}

/**
 * Proyecta un punto físico (xMm, yMm) en la hoja Carta al lienzo normalizado 1500x2000 px
 * definido por las 4 esquinas fiduciales (resultado esperado de cv2.warpPerspective).
 */
export function mmToNormalized(xMm: number, yMm: number): [number, number] {
  const xPx = (xMm - ROI_X_MM) * SCALE_X_PX_PER_MM;
  const yPx = (yMm - ROI_Y_MM) * SCALE_Y_PX_PER_MM;
  return [round2(xPx), round2(yPx)];
}

/**
 * Transformación inversa desde el lienzo normalizado 1500x2000 px a milímetros físicos.
 * Útil para validación geométrica y pruebas automatizadas.
 */
export function normalizedToMm(xPx: number, yPx: number): [number, number] {
  const xMm = ROI_X_MM + xPx / SCALE_X_PX_PER_MM;
  const yMm = ROI_Y_MM + yPx / SCALE_Y_PX_PER_MM;
  return [xMm, yMm];
}

/** Convierte un rectángulo físico (mm) a coordenadas normalizadas (px). */
export function rectMmToNormalized(rect: RectMm): RectPx {
  const [x, y] = mmToNormalized(rect.x, rect.y);
  return {
    x,
    y,
    width: round2(rect.width * SCALE_X_PX_PER_MM),
    height: round2(rect.height * SCALE_Y_PX_PER_MM),
  };
}

/** Devuelve el arreglo ordenado de opciones disponibles según la cantidad (2..5 -> A..E). */
export function getAvailableOptions(count: OptionCount): OptionLetter[] {
  return ALL_OPTIONS.slice(0, count);
}

/** Normaliza y acota la cantidad de preguntas entre 1 y 60. */
export function clampQuestionCount(total: number): number {
  if (!Number.isFinite(total)) return 1;
  return Math.max(1, Math.min(MAX_QUESTIONS, Math.round(total)));
}

/** Construye las especificaciones exactas de los 4 marcadores fiduciales de esquina. */
function buildFiducials(): Record<FiducialCorner, FiducialSpec> {
  const half = FIDUCIAL_SIZE_MM / 2;
  const holeOffset = (FIDUCIAL_SIZE_MM - TL_HOLE_SIZE_MM) / 2; // 3.5 mm desde el borde del marcador TL

  const tlRect: RectMm = {
    x: QUIET_ZONE_MM,
    y: QUIET_ZONE_MM,
    width: FIDUCIAL_SIZE_MM,
    height: FIDUCIAL_SIZE_MM,
  };
  const trRect: RectMm = {
    x: PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
    y: QUIET_ZONE_MM,
    width: FIDUCIAL_SIZE_MM,
    height: FIDUCIAL_SIZE_MM,
  };
  const blRect: RectMm = {
    x: QUIET_ZONE_MM,
    y: PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
    width: FIDUCIAL_SIZE_MM,
    height: FIDUCIAL_SIZE_MM,
  };
  const brRect: RectMm = {
    x: PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
    y: PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM,
    width: FIDUCIAL_SIZE_MM,
    height: FIDUCIAL_SIZE_MM,
  };

  return {
    TL: {
      id: 'TL',
      tipo: 'marco_hueco_orientacion',
      rectMm: tlRect,
      centerMm: [FIDUCIAL_TL_CENTER_X_MM, FIDUCIAL_TL_CENTER_Y_MM],
      centerPx: mmToNormalized(tlRect.x + half, tlRect.y + half),
      innerHoleMm: {
        x: tlRect.x + holeOffset,
        y: tlRect.y + holeOffset,
        width: TL_HOLE_SIZE_MM,
        height: TL_HOLE_SIZE_MM,
      },
    },
    TR: {
      id: 'TR',
      tipo: 'cuadrado_solido',
      rectMm: trRect,
      centerMm: [FIDUCIAL_TR_CENTER_X_MM, FIDUCIAL_TL_CENTER_Y_MM],
      centerPx: mmToNormalized(trRect.x + half, trRect.y + half),
    },
    BL: {
      id: 'BL',
      tipo: 'cuadrado_solido',
      rectMm: blRect,
      centerMm: [FIDUCIAL_TL_CENTER_X_MM, FIDUCIAL_BL_CENTER_Y_MM],
      centerPx: mmToNormalized(blRect.x + half, blRect.y + half),
    },
    BR: {
      id: 'BR',
      tipo: 'cuadrado_solido',
      rectMm: brRect,
      centerMm: [FIDUCIAL_TR_CENTER_X_MM, FIDUCIAL_BL_CENTER_Y_MM],
      centerPx: mmToNormalized(brRect.x + half, brRect.y + half),
    },
  };
}

/**
 * Fuente única de verdad geométrica para:
 * 1) Vista previa SVG en tiempo real
 * 2) Generador PDF vectorial en milímetros exactos
 * 3) Exportador layout_manifest.json sobre lienzo normalizado 1500x2000 px
 */
export function computeSheetGeometry(config: ExamConfig): SheetGeometry {
  const totalN = clampQuestionCount(config.totalPreguntas);
  const fiducials = buildFiducials();

  const roiMm: RectMm = {
    x: ROI_X_MM,
    y: ROI_Y_MM,
    width: ROI_WIDTH_MM,
    height: ROI_HEIGHT_MM,
  };

  const headerMm: RectMm = {
    x: CONTENT_LEFT_MM,
    y: HEADER_TOP_MM,
    width: CONTENT_WIDTH_MM,
    height: HEADER_HEIGHT_MM,
  };

  const headerInfoBoxMm: RectMm = {
    x: CONTENT_LEFT_MM,
    y: HEADER_TOP_MM,
    width: HEADER_INFO_WIDTH_MM,
    height: HEADER_HEIGHT_MM,
  };

  const qrBoxMm: RectMm = {
    x: QR_X_MM,
    y: QR_Y_MM,
    width: QR_SIZE_MM,
    height: QR_SIZE_MM,
  };

  const qrQuietBoxMm: RectMm = {
    x: QR_X_MM - QR_QUIET_MARGIN_MM,
    y: QR_Y_MM - QR_QUIET_MARGIN_MM,
    width: QR_SIZE_MM + QR_QUIET_MARGIN_MM * 2,
    height: QR_SIZE_MM + QR_QUIET_MARGIN_MM * 2,
  };

  const gridMm: RectMm = {
    x: CONTENT_LEFT_MM,
    y: GRID_TOP_MM,
    width: CONTENT_WIDTH_MM,
    height: GRID_HEIGHT_MM,
  };

  const columns: SheetGeometry['columns'] = [
    {
      index: 0,
      xMm: COL_0_X_MM,
      widthMm: COL_WIDTH_MM,
      numberRightXMm: COL_0_X_MM + COL_NUMBER_OFFSET_MM,
      firstBubbleCenterXMm: COL_0_X_MM + COL_FIRST_BUBBLE_OFFSET_MM,
    },
    {
      index: 1,
      xMm: COL_1_X_MM,
      widthMm: COL_WIDTH_MM,
      numberRightXMm: COL_1_X_MM + COL_NUMBER_OFFSET_MM,
      firstBubbleCenterXMm: COL_1_X_MM + COL_FIRST_BUBBLE_OFFSET_MM,
    },
  ];

  // Mapa rápido por número de pregunta para preservar configuraciones personalizadas
  const questionByNum = new Map<number, QuestionConfig>();
  for (const q of config.preguntas) {
    questionByNum.set(q.numero, q);
  }

  const questions: QuestionRowGeometry[] = [];

  for (let numero = 1; numero <= totalN; numero++) {
    const qCfg = questionByNum.get(numero);
    const numOpciones: OptionCount = qCfg?.numOpciones ?? config.opcionesPorDefecto;
    const opcionesDisponibles = getAvailableOptions(numOpciones);
    const availableSet = new Set<OptionLetter>(opcionesDisponibles);

    const respuestasCorrectas = (qCfg?.respuestasCorrectas ?? []).filter((opt) =>
      availableSet.has(opt),
    );

    // Posición fija dentro de la rejilla de 2 x 30 (1..30 en col 0; 31..60 en col 1)
    const columna: 0 | 1 = numero <= ROWS_PER_COLUMN ? 0 : 1;
    const filaEnColumna = (numero - 1) % ROWS_PER_COLUMN;
    const colSpec = columns[columna];

    const rowTopMm = GRID_TOP_MM + COL_HEADER_HEIGHT_MM + filaEnColumna * ROW_HEIGHT_MM;
    const centerYMm = rowTopMm + ROW_HEIGHT_MM / 2;

    const burbujas: BubbleGeometry[] = opcionesDisponibles.map((letra, optIdx) => {
      const cxMm = colSpec.firstBubbleCenterXMm + optIdx * BUBBLE_SPACING_MM;
      const cyMm = centerYMm;
      const [xPx, yPx] = mmToNormalized(cxMm, cyMm);

      return {
        letra,
        cxMm,
        cyMm,
        radiusMm: BUBBLE_RADIUS_MM,
        xPx,
        yPx,
      };
    });

    questions.push({
      numero,
      columna,
      filaEnColumna,
      rowTopMm,
      rowHeightMm: ROW_HEIGHT_MM,
      numberRightXMm: colSpec.numberRightXMm,
      centerYMm,
      opcionesDisponibles,
      respuestasCorrectas,
      burbujas,
    });
  }

  const rxPx = BUBBLE_RADIUS_MM * SCALE_X_PX_PER_MM;
  const ryPx = BUBBLE_RADIUS_MM * SCALE_Y_PX_PER_MM;
  const avgRadiusPx = round2((rxPx + ryPx) / 2);

  return {
    pageMm: { width: PAGE_WIDTH_MM, height: PAGE_HEIGHT_MM },
    quietZoneMm: QUIET_ZONE_MM,
    roiMm,
    canvasPx: { width: CANVAS_WIDTH_PX, height: CANVAS_HEIGHT_PX },
    scalePxPerMm: {
      x: round2(SCALE_X_PX_PER_MM),
      y: round2(SCALE_Y_PX_PER_MM),
    },
    bubbleRadiusMm: BUBBLE_RADIUS_MM,
    bubbleRadiusPx: avgRadiusPx,
    bubbleRadiusXyPx: {
      rx: round2(rxPx),
      ry: round2(ryPx),
    },
    fiducials,
    headerMm,
    headerInfoBoxMm,
    headerNorm: rectMmToNormalized(headerMm),
    dividerYMm: DIVIDER_Y_MM,
    qrBoxMm,
    qrQuietBoxMm,
    qrNorm: rectMmToNormalized(qrBoxMm),
    qrQuietNorm: rectMmToNormalized(qrQuietBoxMm),
    gridMm,
    gridNorm: rectMmToNormalized(gridMm),
    columns,
    colHeaderHeightMm: COL_HEADER_HEIGHT_MM,
    rowHeightMm: ROW_HEIGHT_MM,
    questions,
  };
}
