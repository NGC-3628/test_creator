import type { OptionLetter } from '../types/omr';

/**
 * Constantes geométricas obligatorias de la hoja de respuestas OMR.
 * Todas las dimensiones físicas están expresadas en milímetros (mm) sobre papel Carta (US Letter).
 */

export const ALL_OPTIONS: readonly OptionLetter[] = ['A', 'B', 'C', 'D', 'E'] as const;

// Dimensiones físicas US Letter (Carta)
export const PAGE_WIDTH_MM = 215.9;
export const PAGE_HEIGHT_MM = 279.4;

// Marcadores Fiduciales (4 esquinas)
export const QUIET_ZONE_MM = 10.0;
export const FIDUCIAL_SIZE_MM = 12.0;
export const TL_HOLE_SIZE_MM = 5.0; // Hueco blanco centrado en marcador TL (Superior Izquierda)

// Centros geométricos de los 4 fiduciales (definen las esquinas exactas del ROI para cv2.warpPerspective)
export const FIDUCIAL_TL_CENTER_X_MM = QUIET_ZONE_MM + FIDUCIAL_SIZE_MM / 2; // 16.0 mm
export const FIDUCIAL_TL_CENTER_Y_MM = QUIET_ZONE_MM + FIDUCIAL_SIZE_MM / 2; // 16.0 mm
export const FIDUCIAL_TR_CENTER_X_MM = PAGE_WIDTH_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM / 2; // 199.9 mm
export const FIDUCIAL_BL_CENTER_Y_MM = PAGE_HEIGHT_MM - QUIET_ZONE_MM - FIDUCIAL_SIZE_MM / 2; // 263.4 mm

// Rectángulo ROI (delimitado por los 4 centros fiduciales)
export const ROI_X_MM = FIDUCIAL_TL_CENTER_X_MM; // 16.0 mm
export const ROI_Y_MM = FIDUCIAL_TL_CENTER_Y_MM; // 16.0 mm
export const ROI_WIDTH_MM = FIDUCIAL_TR_CENTER_X_MM - FIDUCIAL_TL_CENTER_X_MM; // 183.9 mm
export const ROI_HEIGHT_MM = FIDUCIAL_BL_CENTER_Y_MM - FIDUCIAL_TL_CENTER_Y_MM; // 247.4 mm

// Lienzo normalizado objetivo en OpenCV (cv2.warpPerspective -> 1500 x 2000 px)
export const CANVAS_WIDTH_PX = 1500;
export const CANVAS_HEIGHT_PX = 2000;

export const SCALE_X_PX_PER_MM = CANVAS_WIDTH_PX / ROI_WIDTH_MM; // ≈ 8.156607 px/mm
export const SCALE_Y_PX_PER_MM = CANVAS_HEIGHT_PX / ROI_HEIGHT_MM; // ≈ 8.084074 px/mm

// Franja segura horizontal de contenido (4 mm libres respecto a los bordes interiores de los fiduciales)
export const CONTENT_LEFT_MM = 26.0;
export const CONTENT_RIGHT_MM = 189.9;
export const CONTENT_WIDTH_MM = CONTENT_RIGHT_MM - CONTENT_LEFT_MM; // 163.9 mm

// Encabezado: Franja superior del ROI (Y: 0% a 16%)
export const HEADER_ROI_START_PCT = 0.0;
export const HEADER_ROI_END_PCT = 0.16;
export const HEADER_TOP_MM = ROI_Y_MM + ROI_HEIGHT_MM * HEADER_ROI_START_PCT; // 16.0 mm
export const HEADER_BOTTOM_MM = ROI_Y_MM + ROI_HEIGHT_MM * HEADER_ROI_END_PCT; // 55.584 mm
export const HEADER_HEIGHT_MM = HEADER_BOTTOM_MM - HEADER_TOP_MM; // 39.584 mm

// Código QR reservado a la derecha del encabezado (28 mm x 28 mm + margen blanco alrededor)
export const QR_SIZE_MM = 28.0;
export const QR_QUIET_MARGIN_MM = 2.0;
export const QR_X_MM = CONTENT_RIGHT_MM - QR_QUIET_MARGIN_MM - QR_SIZE_MM; // 159.9 mm
export const QR_Y_MM = HEADER_TOP_MM + (HEADER_HEIGHT_MM - QR_SIZE_MM) / 2; // 21.792 mm

// Caja izquierda del encabezado (datos del examen / alumno), sin solaparse con zona tranquila del QR
export const HEADER_INFO_WIDTH_MM = 128.0; // 26.0 .. 154.0 mm (deja 3.9 mm hasta zona tranquila del QR)

// Línea divisoria sutil entre encabezado y cuadrícula (Y = 17% del ROI)
export const DIVIDER_Y_MM = ROI_Y_MM + ROI_HEIGHT_MM * 0.17; // 58.058 mm

// Cuadrícula de Respuestas: Y: 18% a 97% del ROI
export const GRID_ROI_START_PCT = 0.18;
export const GRID_ROI_END_PCT = 0.97;
export const GRID_TOP_MM = ROI_Y_MM + ROI_HEIGHT_MM * GRID_ROI_START_PCT; // 60.532 mm
export const GRID_BOTTOM_MM = ROI_Y_MM + ROI_HEIGHT_MM * GRID_ROI_END_PCT; // 255.978 mm
export const GRID_HEIGHT_MM = GRID_BOTTOM_MM - GRID_TOP_MM; // 195.446 mm

export const NUM_COLUMNS = 2;
export const ROWS_PER_COLUMN = 30;
export const MAX_QUESTIONS = NUM_COLUMNS * ROWS_PER_COLUMN; // 60
export const COL_HEADER_HEIGHT_MM = 6.0;
export const ROW_HEIGHT_MM = (GRID_HEIGHT_MM - COL_HEADER_HEIGHT_MM) / ROWS_PER_COLUMN; // ≈ 6.31487 mm

// Geometría de burbujas
export const BUBBLE_DIAMETER_MM = 4.5;
export const BUBBLE_RADIUS_MM = BUBBLE_DIAMETER_MM / 2; // 2.25 mm
export const BUBBLE_SPACING_MM = 7.5; // Separación uniforme entre centros
export const BUBBLE_STROKE_PT = 1.2;
export const BUBBLE_STROKE_MM = (BUBBLE_STROKE_PT * 25.4) / 72; // ≈ 0.42333 mm
export const BUBBLE_STROKE_COLOR = '#222222';
export const BUBBLE_TEXT_COLOR = '#666666';

// Geometría fija de las 2 columnas (Columna 1: 1-30, Columna 2: 31-60)
export const COL_WIDTH_MM = 74.0;
export const COL_GUTTER_MM = CONTENT_WIDTH_MM - COL_WIDTH_MM * 2; // 15.9 mm
export const COL_0_X_MM = CONTENT_LEFT_MM; // 26.0 mm
export const COL_1_X_MM = CONTENT_LEFT_MM + COL_WIDTH_MM + COL_GUTTER_MM; // 115.9 mm
export const COL_NUMBER_OFFSET_MM = 21.5; // Número de pregunta alineado a la derecha en colX + 21.5 mm
export const COL_FIRST_BUBBLE_OFFSET_MM = 31.0; // Centro de burbuja 'A' en colX + 31.0 mm (última 'E' en colX + 61.0 mm)
