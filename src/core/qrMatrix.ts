import QRCode from 'qrcode';
import type { ExamConfig } from '../types/omr';

export interface QrMatrixResult {
  size: number;
  modules: boolean[][];
  payload: string;
}

/**
 * Construye una carga útil JSON compacta y determinista para el Código QR del examen.
 * Permite al motor Python identificar examen, grado, sección y cantidad de reactivos tras el escaneo.
 */
export function buildQrPayload(config: ExamConfig): string {
  const payloadObj = {
    v: '1.0',
    t: config.titulo.trim() || 'Examen',
    tp: config.tipoExamen.trim() || 'General',
    g: config.grado.trim() || '-',
    s: config.seccion.trim() || '-',
    f: config.fecha.trim() || '',
    n: config.totalPreguntas,
    cal: config.modoCalibracion ? 1 : 0,
  };
  return JSON.stringify(payloadObj);
}

/**
 * Genera la matriz booleana del Código QR de manera síncrona y determinista.
 * Tanto la vista previa SVG como jsPDF dibujan rectángulos vectoriales puros a partir de esta matriz.
 */
export function generateQrMatrix(config: ExamConfig): QrMatrixResult {
  const payload = buildQrPayload(config);
  const qr = QRCode.create(payload, { errorCorrectionLevel: 'M' });
  const size = qr.modules.size;
  const data = qr.modules.data;
  const modules: boolean[][] = [];

  for (let row = 0; row < size; row++) {
    const rowArr: boolean[] = [];
    for (let col = 0; col < size; col++) {
      rowArr.push(Boolean(data[row * size + col]));
    }
    modules.push(rowArr);
  }

  return { size, modules, payload };
}
