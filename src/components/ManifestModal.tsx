import React, { useState } from 'react';
import { Check, Copy, Download, X } from 'lucide-react';
import type { LayoutManifest } from '../types/omr';

interface ManifestModalProps {
  manifest: LayoutManifest;
  onClose: () => void;
  onDownload: () => void;
}

export const ManifestModal: React.FC<ManifestModalProps> = ({
  manifest,
  onClose,
  onDownload,
}) => {
  const [copied, setCopied] = useState(false);
  const formattedJson = JSON.stringify(manifest, null, 2);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(formattedJson);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Silencioso si el navegador restringe portapapeles
    }
  };

  return (
    <div className="modal-backdrop no-print" role="dialog" aria-modal="true" aria-label="Inspección de layout_manifest.json">
      <div className="modal-card">
        <div className="modal-header">
          <div>
            <h3>layout_manifest.json</h3>
            <p>
              Lienzo: {manifest.canvas_normalizado.width}×{manifest.canvas_normalizado.height} px ·
              Radio burbuja: {manifest.radio_burbuja_px} px · {manifest.total_preguntas} preguntas
            </p>
          </div>
          <div className="modal-actions">
            <button type="button" className="btn btn-secondary" onClick={handleCopy}>
              {copied ? <Check size={15} /> : <Copy size={15} />}
              <span>{copied ? 'Copiado' : 'Copiar'}</span>
            </button>
            <button type="button" className="btn btn-primary" onClick={onDownload}>
              <Download size={15} />
              <span>Descargar JSON</span>
            </button>
            <button
              type="button"
              className="icon-btn"
              onClick={onClose}
              aria-label="Cerrar visor JSON"
            >
              <X size={18} />
            </button>
          </div>
        </div>
        <pre className="json-viewer">{formattedJson}</pre>
      </div>
    </div>
  );
};
