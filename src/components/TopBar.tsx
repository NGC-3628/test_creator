import React from 'react';
import {
  Download,
  FileJson,
  FileText,
  Printer,
  ScanLine,
} from 'lucide-react';

interface TopBarProps {
  totalPreguntas: number;
  answeredCount: number;
  modoCalibracion: boolean;
  onDownloadPdf: () => void;
  onDownloadJson: () => void;
  onInspectJson: () => void;
  onPrint: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  totalPreguntas,
  answeredCount,
  modoCalibracion,
  onDownloadPdf,
  onDownloadJson,
  onInspectJson,
  onPrint,
}) => {
  return (
    <header className="top-bar no-print">
      <div className="top-bar-brand">
        <div className="brand-icon" aria-hidden="true">
          <ScanLine size={20} />
        </div>
        <div>
          <h1>OMR Studio — Diseñador de Hojas de Respuestas</h1>
          <div className="brand-badges">
            <span className="badge">Carta 215.9 × 279.4 mm</span>
            <span className="badge">Lienzo ROI 1500 × 2000 px</span>
            <span className="badge">
              {totalPreguntas} {totalPreguntas === 1 ? 'reactivo' : 'reactivos'} ·{' '}
              {answeredCount} con clave
            </span>
            {modoCalibracion && (
              <span className="badge badge-amber">Modo Calibración OMR</span>
            )}
          </div>
        </div>
      </div>

      <div className="top-bar-actions">
        <button
          type="button"
          className="btn btn-ghost"
          onClick={onInspectJson}
          title="Inspeccionar estructura de layout_manifest.json"
        >
          <FileJson size={16} />
          <span>Ver JSON</span>
        </button>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={onPrint}
          title="Imprimir directamente hoja tamaño Carta"
        >
          <Printer size={16} />
          <span>Imprimir</span>
        </button>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={onDownloadJson}
        >
          <Download size={16} />
          <span>Exportar layout_manifest.json</span>
        </button>

        <button
          type="button"
          className="btn btn-primary"
          onClick={onDownloadPdf}
        >
          <FileText size={16} />
          <span>Descargar PDF Imprimible</span>
        </button>
      </div>
    </header>
  );
};
