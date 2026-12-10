import { jsPDF } from 'jspdf';
import {
  ALL_OPTIONS,
  BUBBLE_STROKE_MM,
  GRID_BOTTOM_MM,
  ROWS_PER_COLUMN,
} from './omrConstants';
import { buildSafeFilenamePrefix } from './manifestGenerator';
import { generateQrMatrix } from './qrMatrix';
import type { ExamConfig, FiducialCorner, SheetGeometry } from '../types/omr';

/**
 * Construye el documento PDF vectorial tamaño Carta (215.9 x 279.4 mm) listo para impresión láser.
 * Cada coordenada (fiduciales, encabezado, QR y burbujas) proviene directamente de SheetGeometry
 * para garantizar coincidencia matemática exacta con layout_manifest.json.
 */
export function buildSheetPdf(config: ExamConfig, geometry: SheetGeometry): jsPDF {
  const doc = new jsPDF({
    orientation: 'portrait',
    unit: 'mm',
    format: [geometry.pageMm.width, geometry.pageMm.height],
    compress: true,
  });

  // Fondo blanco puro para toda la hoja Carta
  doc.setFillColor(255, 255, 255);
  doc.rect(0, 0, geometry.pageMm.width, geometry.pageMm.height, 'F');

  // 1. Marcadores Fiduciales (4 esquinas con margen de seguridad 10 mm)
  drawFiducials(doc, geometry);

  // 2. Encabezado (Franja Superior del ROI, Y: 0% a 16%)
  drawHeader(doc, config, geometry);

  // 3. Línea divisoria sutil en Y = 17% del ROI (sin acercarse a los fiduciales)
  doc.setDrawColor(210, 210, 210);
  doc.setLineWidth(0.25);
  doc.line(
    geometry.headerMm.x,
    geometry.dividerYMm,
    geometry.headerMm.x + geometry.headerMm.width,
    geometry.dividerYMm,
  );

  // 4. Cuadrícula de Respuestas (Y: 18% a 97% del ROI)
  drawAnswerGrid(doc, config, geometry);

  return doc;
}

/** Dibuja los 4 marcadores fiduciales: 3 sólidos y 1 marco hueco de orientación en TL. */
function drawFiducials(doc: jsPDF, geometry: SheetGeometry): void {
  const corners: FiducialCorner[] = ['TL', 'TR', 'BL', 'BR'];
  for (const key of corners) {
    const f = geometry.fiducials[key];
    doc.setFillColor(0, 0, 0);
    doc.rect(f.rectMm.x, f.rectMm.y, f.rectMm.width, f.rectMm.height, 'F');

    if (f.innerHoleMm) {
      doc.setFillColor(255, 255, 255);
      doc.rect(
        f.innerHoleMm.x,
        f.innerHoleMm.y,
        f.innerHoleMm.width,
        f.innerHoleMm.height,
        'F',
      );
    }
  }
}

/** Dibuja el encabezado izquierdo (datos del examen y alumno) y el QR derecho (28x28 mm). */
function drawHeader(doc: jsPDF, config: ExamConfig, geometry: SheetGeometry): void {
  const info = geometry.headerInfoBoxMm;
  const x = info.x;
  const topY = info.y;

  // Título principal del examen
  doc.setTextColor(17, 24, 39);
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(13.5);
  const titleText = config.titulo.trim() || 'HOJA DE RESPUESTAS OMR';
  doc.text(titleText, x, topY + 5.2, { maxWidth: info.width - 2 });

  // Etiqueta opcional de Modo Prueba / Calibración OMR
  if (config.modoCalibracion) {
    doc.setFillColor(243, 244, 246);
    doc.setDrawColor(156, 163, 175);
    doc.setLineWidth(0.25);
    doc.roundedRect(x, topY + 7.4, 52, 4.6, 0.8, 0.8, 'FD');
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(7.2);
    doc.setTextColor(55, 65, 81);
    doc.text('MODO CALIBRACIÓN OMR', x + 2.2, topY + 10.5);
  }

  // Fila 1 de campos del alumno: Nombre del Alumno
  const nameY = topY + 17.5;
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(8.2);
  doc.setTextColor(55, 65, 81);
  doc.text('NOMBRE DEL ALUMNO:', x, nameY);

  doc.setDrawColor(120, 120, 120);
  doc.setLineWidth(0.28);
  doc.line(x + 35, nameY + 0.6, x + info.width, nameY + 0.6);

  // Fila 2: Grado, Sección, Tipo de Examen y Fecha
  const metaY = topY + 25.0;
  drawLabeledField(doc, x, metaY, 27, 'GRADO:', config.grado);
  drawLabeledField(doc, x + 29, metaY, 27, 'SECCIÓN:', config.seccion);
  drawLabeledField(doc, x + 58, metaY, 41, 'TIPO:', config.tipoExamen);
  drawLabeledField(doc, x + 101, metaY, 27, 'FECHA:', config.fecha);

  // Fila 3: Instrucción breve de llenado (texto limpio y claro para el estudiante)
  const instY = topY + 32.5;
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(7.3);
  doc.setTextColor(95, 99, 104);
  doc.text(
    `Rellene completamente el círculo con lápiz No. 2 o bolígrafo negro. Reactivos activos: ${geometry.questions.length} de 60.`,
    x,
    instY,
    { maxWidth: info.width },
  );

  // Bloque derecho: QR reservado de 28x28 mm con margen blanco alrededor
  if (config.incluirQr) {
    const qr = generateQrMatrix(config);
    const qrX = geometry.qrBoxMm.x;
    const qrY = geometry.qrBoxMm.y;
    const moduleSize = geometry.qrBoxMm.width / qr.size;

    // Fondo blanco explícito en la zona tranquila del QR
    doc.setFillColor(255, 255, 255);
    doc.rect(
      geometry.qrQuietBoxMm.x,
      geometry.qrQuietBoxMm.y,
      geometry.qrQuietBoxMm.width,
      geometry.qrQuietBoxMm.height,
      'F',
    );

    doc.setFillColor(0, 0, 0);
    for (let r = 0; r < qr.size; r++) {
      for (let c = 0; c < qr.size; c++) {
        if (qr.modules[r][c]) {
          // +0.02 mm evita micro-fisuras por redondeo entre módulos adyacentes
          doc.rect(
            qrX + c * moduleSize,
            qrY + r * moduleSize,
            moduleSize + 0.02,
            moduleSize + 0.02,
            'F',
          );
        }
      }
    }
  } else if (config.modoCalibracion) {
    // En modo calibración sin QR, se deja un marco punteado muy tenue que no interfiere con OMR
    doc.setDrawColor(210, 210, 210);
    doc.setLineWidth(0.2);
    doc.setLineDashPattern([1.2, 1.2], 0);
    doc.rect(
      geometry.qrBoxMm.x,
      geometry.qrBoxMm.y,
      geometry.qrBoxMm.width,
      geometry.qrBoxMm.height,
      'S',
    );
    doc.setLineDashPattern([], 0);
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(6.5);
    doc.setTextColor(170, 170, 170);
    doc.text(
      'QR DESACTIVADO',
      geometry.qrBoxMm.x + geometry.qrBoxMm.width / 2,
      geometry.qrBoxMm.y + geometry.qrBoxMm.height / 2,
      { align: 'center', baseline: 'middle' },
    );
  }
}

/** Dibuja un campo con etiqueta y valor prellenado o línea en blanco para escribir. */
function drawLabeledField(
  doc: jsPDF,
  x: number,
  y: number,
  width: number,
  label: string,
  value: string,
): void {
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(7.5);
  doc.setTextColor(55, 65, 81);
  doc.text(label, x, y);

  const labelWidth = doc.getTextWidth(label) + 1.4;
  const lineStart = x + labelWidth;
  const lineEnd = x + width;

  if (lineEnd > lineStart + 2) {
    doc.setDrawColor(135, 135, 135);
    doc.setLineWidth(0.24);
    doc.line(lineStart, y + 0.6, lineEnd, y + 0.6);

    const trimmed = value.trim();
    if (trimmed) {
      doc.setFont('helvetica', 'normal');
      doc.setFontSize(7.8);
      doc.setTextColor(17, 24, 39);
      doc.text(trimmed, lineStart + 0.8, y - 0.1, {
        maxWidth: lineEnd - lineStart - 1.2,
      });
    }
  }
}

/** Dibuja las preguntas activas (1..N) en sus posiciones fijas dentro de la rejilla de 2x30. */
function drawAnswerGrid(doc: jsPDF, config: ExamConfig, geometry: SheetGeometry): void {
  const totalN = geometry.questions.length;

  // Encabezados de columna sólo para columnas que contienen preguntas activas
  for (const col of geometry.columns) {
    const colQuestions = geometry.questions.filter((q) => q.columna === col.index);
    if (colQuestions.length === 0) continue;

    const maxOptsInCol = Math.max(...colQuestions.map((q) => q.opcionesDisponibles.length));
    const headerBaselineY = geometry.gridMm.y + geometry.colHeaderHeightMm - 1.8;

    doc.setFont('helvetica', 'bold');
    doc.setFontSize(7.5);
    doc.setTextColor(80, 80, 80);
    doc.text('#', col.numberRightXMm, headerBaselineY, { align: 'right' });

    for (let i = 0; i < maxOptsInCol; i++) {
      const letter = ALL_OPTIONS[i];
      const cx = col.firstBubbleCenterXMm + i * 7.5;
      doc.text(letter, cx, headerBaselineY, { align: 'center' });
    }

    // Línea sutil bajo cabecera de columna
    doc.setDrawColor(200, 200, 200);
    doc.setLineWidth(0.22);
    doc.line(
      col.xMm + 8,
      geometry.gridMm.y + geometry.colHeaderHeightMm - 0.4,
      col.xMm + col.widthMm - 4,
      geometry.gridMm.y + geometry.colHeaderHeightMm - 0.4,
    );
  }

  // Filas activas 1..N (posiciones fijas; filas N+1..60 permanecen completamente en blanco)
  for (const q of geometry.questions) {
    // Separador sutil cada 5 preguntas para legibilidad visual (sin tocar las burbujas)
    if (q.filaEnColumna > 0 && q.filaEnColumna % 5 === 0) {
      const colSpec = geometry.columns[q.columna];
      doc.setDrawColor(230, 230, 230);
      doc.setLineWidth(0.15);
      doc.line(colSpec.xMm + 8, q.rowTopMm, colSpec.xMm + colSpec.widthMm - 4, q.rowTopMm);
    }

    // Número de pregunta alineado a la derecha
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(8.2);
    doc.setTextColor(45, 45, 45);
    doc.text(`${q.numero}.`, q.numberRightXMm, q.centerYMm, {
      align: 'right',
      baseline: 'middle',
    });

    // Burbujas (diámetro 4.5 mm -> radio 2.25 mm; borde #222222 1.2 pt; letra #666666)
    for (const b of q.burbujas) {
      doc.setFillColor(255, 255, 255);
      doc.setDrawColor(34, 34, 34); // #222222
      doc.setLineWidth(BUBBLE_STROKE_MM); // 1.2 pt ≈ 0.4233 mm
      doc.circle(b.cxMm, b.cyMm, b.radiusMm, 'FD');

      doc.setFont('helvetica', 'bold');
      doc.setFontSize(7.2);
      doc.setTextColor(102, 102, 102); // #666666
      doc.text(b.letra, b.cxMm, b.cyMm + 0.12, {
        align: 'center',
        baseline: 'middle',
      });
    }
  }

  // Pie de página muy discreto por debajo de GRID_BOTTOM_MM (97% ROI) sin invadir la zona de fiduciales
  if (totalN > 0 && GRID_BOTTOM_MM < geometry.fiducials.BL.rectMm.y) {
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(6.5);
    doc.setTextColor(145, 145, 145);
    const footerText = config.modoCalibracion
      ? `OMR Studio · Hoja de Calibración (${totalN}/${ROWS_PER_COLUMN * 2} reactivos) · Carta 215.9×279.4 mm`
      : `OMR Studio · ${totalN} reactivos · Carta 215.9×279.4 mm`;
    doc.text(footerText, geometry.pageMm.width / 2, GRID_BOTTOM_MM + 4.2, {
      align: 'center',
    });
  }
}

/** Genera y descarga el PDF vectorial imprimible en el navegador. */
export function downloadSheetPdf(config: ExamConfig, geometry: SheetGeometry): void {
  const doc = buildSheetPdf(config, geometry);
  const prefix = buildSafeFilenamePrefix(config.titulo, config.modoCalibracion);
  doc.save(`${prefix}_hoja_omr.pdf`);
}
