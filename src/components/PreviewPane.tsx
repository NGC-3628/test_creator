import React, { useState } from 'react';
import { Crosshair, Eye, ZoomIn, ZoomOut } from 'lucide-react';
import type { QrMatrixResult } from '../core/qrMatrix';
import type { ExamConfig, SheetGeometry } from '../types/omr';
import { type HoveredBubbleInfo, SheetPreviewSvg } from './SheetPreviewSvg';

interface PreviewPaneProps {
  config: ExamConfig;
  geometry: SheetGeometry;
  qrMatrix: QrMatrixResult;
}

const ZOOM_OPTIONS = [
  { label: '70%', value: 0.7 },
  { label: '90%', value: 0.9 },
  { label: '100%', value: 1.0 },
  { label: '125%', value: 1.25 },
];

export const PreviewPane: React.FC<PreviewPaneProps> = ({
  config,
  geometry,
  qrMatrix,
}) => {
  const [zoom, setZoom] = useState<number>(0.9);
  const [showTechnicalOverlay, setShowTechnicalOverlay] = useState<boolean>(true);
  const [highlightCorrectAnswers, setHighlightCorrectAnswers] = useState<boolean>(true);
  const [hovered, setHovered] = useState<HoveredBubbleInfo | null>(null);

  // Tamaño base en pantalla en px manteniendo proporción exacta 215.9 : 279.4
  const baseWidthPx = 680;
  const sheetWidthPx = Math.round(baseWidthPx * zoom);

  return (
    <main className="preview-pane" aria-label="Vista previa de hoja de respuestas">
      <div className="preview-toolbar no-print">
        <div className="toolbar-group">
          <button
            type="button"
            className={`toggle-chip ${showTechnicalOverlay ? 'is-on' : ''}`}
            onClick={() => setShowTechnicalOverlay((prev) => !prev)}
            title="Muestra ROI 1500×2000 px, centros fiduciales y franjas (solo en pantalla)"
          >
            <Crosshair size={14} />
            <span>Capa técnica OMR</span>
          </button>

          <button
            type="button"
            className={`toggle-chip ${highlightCorrectAnswers ? 'is-on' : ''}`}
            onClick={() => setHighlightCorrectAnswers((prev) => !prev)}
            title="Resalta respuestas correctas solo en vista previa"
          >
            <Eye size={14} />
            <span>Resaltar clave</span>
          </button>
        </div>

        <div className="toolbar-group">
          <button
            type="button"
            className="icon-btn"
            onClick={() => setZoom((z) => Math.max(0.55, Number((z - 0.1).toFixed(2))))}
            aria-label="Reducir zoom"
          >
            <ZoomOut size={15} />
          </button>
          <div className="zoom-pills">
            {ZOOM_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                className={`zoom-pill ${Math.abs(zoom - opt.value) < 0.02 ? 'is-active' : ''}`}
                onClick={() => setZoom(opt.value)}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={() => setZoom((z) => Math.min(1.5, Number((z + 0.1).toFixed(2))))}
            aria-label="Aumentar zoom"
          >
            <ZoomIn size={15} />
          </button>
        </div>
      </div>

      <div className="coord-readout no-print">
        {hovered ? (
          <span>
            <strong>
              Pregunta {hovered.numero} · Opción {hovered.bubble.letra}
            </strong>{' '}
            — Físico: ({hovered.bubble.cxMm.toFixed(2)} mm, {hovered.bubble.cyMm.toFixed(2)} mm) ·
            Normalizado ROI 1500×2000: <code>[{hovered.bubble.xPx}, {hovered.bubble.yPx}]</code> ·
            Radio: {geometry.bubbleRadiusPx} px
          </span>
        ) : (
          <span>
            Pasa el cursor sobre cualquier burbuja para inspeccionar su coordenada exacta en{' '}
            <code>layout_manifest.json</code> (el PDF impreso nunca incluye capas de depuración).
          </span>
        )}
      </div>

      <div className="preview-scroll">
        {/* Vista de pantalla interactiva */}
        <div
          className="paper-sheet no-print"
          style={{
            width: `${sheetWidthPx}px`,
            aspectRatio: `${geometry.pageMm.width} / ${geometry.pageMm.height}`,
          }}
        >
          <SheetPreviewSvg
            config={config}
            geometry={geometry}
            qrMatrix={qrMatrix}
            showTechnicalOverlay={showTechnicalOverlay}
            highlightCorrectAnswers={highlightCorrectAnswers}
            onHoverBubble={setHovered}
          />
        </div>

        {/* Lienzo puro exclusivo para window.print() sin capas técnicas ni resaltado */}
        <div className="print-only-sheet" aria-hidden="true">
          <SheetPreviewSvg
            config={config}
            geometry={geometry}
            qrMatrix={qrMatrix}
            showTechnicalOverlay={false}
            highlightCorrectAnswers={false}
          />
        </div>
      </div>
    </main>
  );
};
