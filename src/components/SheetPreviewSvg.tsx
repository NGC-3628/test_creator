import React from 'react';
import {
  ALL_OPTIONS,
  BUBBLE_STROKE_COLOR,
  BUBBLE_STROKE_MM,
  BUBBLE_TEXT_COLOR,
  GRID_BOTTOM_MM,
  ROWS_PER_COLUMN,
} from '../core/omrConstants';
import type { QrMatrixResult } from '../core/qrMatrix';
import type { BubbleGeometry, ExamConfig, FiducialCorner, SheetGeometry } from '../types/omr';

export interface HoveredBubbleInfo {
  numero: number;
  bubble: BubbleGeometry;
}

interface SheetPreviewSvgProps {
  config: ExamConfig;
  geometry: SheetGeometry;
  qrMatrix: QrMatrixResult;
  showTechnicalOverlay: boolean;
  highlightCorrectAnswers: boolean;
  onHoverBubble?: (info: HoveredBubbleInfo | null) => void;
}

/**
 * Renderiza la hoja de respuestas en SVG usando exactamente las coordenadas en mm
 * provenientes de SheetGeometry (idénticas al PDF y al manifiesto JSON).
 * La capa técnica y el resaltado de clave se ocultan automáticamente en impresión (@media print).
 */
export const SheetPreviewSvg: React.FC<SheetPreviewSvgProps> = ({
  config,
  geometry,
  qrMatrix,
  showTechnicalOverlay,
  highlightCorrectAnswers,
  onHoverBubble,
}) => {
  const fiducialKeys: FiducialCorner[] = ['TL', 'TR', 'BL', 'BR'];
  const totalN = geometry.questions.length;
  const info = geometry.headerInfoBoxMm;
  const moduleSize = geometry.qrBoxMm.width / qrMatrix.size;

  return (
    <svg
      className="sheet-svg"
      viewBox={`0 0 ${geometry.pageMm.width} ${geometry.pageMm.height}`}
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label="Vista previa de hoja de respuestas OMR tamaño Carta"
    >
      {/* Fondo blanco de hoja Carta */}
      <rect
        x={0}
        y={0}
        width={geometry.pageMm.width}
        height={geometry.pageMm.height}
        fill="#FFFFFF"
      />

      {/* Capa técnica OMR (sólo pantalla, jamás se imprime) */}
      {showTechnicalOverlay && (
        <g className="omr-overlay no-print" pointerEvents="none">
          {/* Margen de seguridad (quiet zone 10 mm) */}
          <rect
            x={geometry.quietZoneMm}
            y={geometry.quietZoneMm}
            width={geometry.pageMm.width - geometry.quietZoneMm * 2}
            height={geometry.pageMm.height - geometry.quietZoneMm * 2}
            fill="none"
            stroke="#94A3B8"
            strokeWidth={0.25}
            strokeDasharray="1.5 1.5"
          />

          {/* Rectángulo ROI definido por los 4 centros fiduciales -> 1500x2000 px */}
          <rect
            x={geometry.roiMm.x}
            y={geometry.roiMm.y}
            width={geometry.roiMm.width}
            height={geometry.roiMm.height}
            fill="none"
            stroke="#2563EB"
            strokeWidth={0.35}
          />
          <text
            x={geometry.roiMm.x + 1.5}
            y={geometry.roiMm.y + 3.2}
            fontSize={2.4}
            fill="#2563EB"
            fontFamily="monospace"
          >
            ROI 1500×2000 px ({geometry.roiMm.width.toFixed(1)}×{geometry.roiMm.height.toFixed(1)} mm)
          </text>

          {/* Franja Encabezado (Y: 0% a 16% del ROI) */}
          <rect
            x={geometry.headerMm.x}
            y={geometry.headerMm.y}
            width={geometry.headerMm.width}
            height={geometry.headerMm.height}
            fill="rgba(37, 99, 235, 0.04)"
            stroke="#60A5FA"
            strokeWidth={0.22}
            strokeDasharray="1.2 1.2"
          />

          {/* Zona tranquila del QR */}
          <rect
            x={geometry.qrQuietBoxMm.x}
            y={geometry.qrQuietBoxMm.y}
            width={geometry.qrQuietBoxMm.width}
            height={geometry.qrQuietBoxMm.height}
            fill="rgba(16, 185, 129, 0.06)"
            stroke="#10B981"
            strokeWidth={0.22}
            strokeDasharray="1 1"
          />

          {/* Franja Cuadrícula (Y: 18% a 97% del ROI) */}
          <rect
            x={geometry.gridMm.x}
            y={geometry.gridMm.y}
            width={geometry.gridMm.width}
            height={geometry.gridMm.height}
            fill="rgba(14, 165, 233, 0.03)"
            stroke="#38BDF8"
            strokeWidth={0.22}
            strokeDasharray="1.2 1.2"
          />
        </g>
      )}

      {/* 1. Marcadores Fiduciales (4 esquinas con margen de 10 mm) */}
      <g className="fiducials">
        {fiducialKeys.map((key) => {
          const f = geometry.fiducials[key];
          return (
            <g key={key}>
              <rect
                x={f.rectMm.x}
                y={f.rectMm.y}
                width={f.rectMm.width}
                height={f.rectMm.height}
                fill="#000000"
              />
              {f.innerHoleMm && (
                <rect
                  x={f.innerHoleMm.x}
                  y={f.innerHoleMm.y}
                  width={f.innerHoleMm.width}
                  height={f.innerHoleMm.height}
                  fill="#FFFFFF"
                />
              )}
              {showTechnicalOverlay && (
                <g className="no-print" pointerEvents="none">
                  <line
                    x1={f.centerMm[0] - 2}
                    y1={f.centerMm[1]}
                    x2={f.centerMm[0] + 2}
                    y2={f.centerMm[1]}
                    stroke="#EF4444"
                    strokeWidth={0.3}
                  />
                  <line
                    x1={f.centerMm[0]}
                    y1={f.centerMm[1] - 2}
                    x2={f.centerMm[0]}
                    y2={f.centerMm[1] + 2}
                    stroke="#EF4444"
                    strokeWidth={0.3}
                  />
                </g>
              )}
            </g>
          );
        })}
      </g>

      {/* 2. Encabezado (Izquierda: datos del examen/alumno, Derecha: QR 28x28 mm) */}
      <g className="sheet-header">
        <text
          x={info.x}
          y={info.y + 5.2}
          fontSize={4.8}
          fontWeight={700}
          fill="#111827"
          fontFamily="Helvetica, Arial, sans-serif"
        >
          {(config.titulo.trim() || 'HOJA DE RESPUESTAS OMR').slice(0, 52)}
        </text>

        {config.modoCalibracion && (
          <g>
            <rect
              x={info.x}
              y={info.y + 7.4}
              width={52}
              height={4.6}
              rx={0.8}
              fill="#F3F4F6"
              stroke="#9CA3AF"
              strokeWidth={0.25}
            />
            <text
              x={info.x + 2.2}
              y={info.y + 10.5}
              fontSize={2.5}
              fontWeight={700}
              fill="#374151"
              fontFamily="Helvetica, Arial, sans-serif"
            >
              MODO CALIBRACIÓN OMR
            </text>
          </g>
        )}

        {/* Campo: Nombre del Alumno */}
        <text
          x={info.x}
          y={info.y + 17.5}
          fontSize={2.9}
          fontWeight={700}
          fill="#374151"
          fontFamily="Helvetica, Arial, sans-serif"
        >
          NOMBRE DEL ALUMNO:
        </text>
        <line
          x1={info.x + 35}
          y1={info.y + 18.1}
          x2={info.x + info.width}
          y2={info.y + 18.1}
          stroke="#787878"
          strokeWidth={0.28}
        />

        {/* Fila 2: Grado, Sección, Tipo de Examen y Fecha */}
        <SvgLabeledField
          x={info.x}
          y={info.y + 25.0}
          width={27}
          label="GRADO:"
          labelWidth={12.5}
          value={config.grado}
        />
        <SvgLabeledField
          x={info.x + 29}
          y={info.y + 25.0}
          width={27}
          label="SECCIÓN:"
          labelWidth={15.5}
          value={config.seccion}
        />
        <SvgLabeledField
          x={info.x + 58}
          y={info.y + 25.0}
          width={41}
          label="TIPO:"
          labelWidth={9.5}
          value={config.tipoExamen}
        />
        <SvgLabeledField
          x={info.x + 101}
          y={info.y + 25.0}
          width={27}
          label="FECHA:"
          labelWidth={12}
          value={config.fecha}
        />

        {/* Instrucción de llenado */}
        <text
          x={info.x}
          y={info.y + 32.5}
          fontSize={2.55}
          fill="#5F6368"
          fontFamily="Helvetica, Arial, sans-serif"
        >
          Rellene completamente el círculo con lápiz No. 2 o bolígrafo negro. Reactivos activos:{' '}
          {totalN} de 60.
        </text>

        {/* Código QR derecho (28x28 mm con margen blanco alrededor) */}
        {config.incluirQr ? (
          <g className="qr-block">
            <rect
              x={geometry.qrQuietBoxMm.x}
              y={geometry.qrQuietBoxMm.y}
              width={geometry.qrQuietBoxMm.width}
              height={geometry.qrQuietBoxMm.height}
              fill="#FFFFFF"
            />
            {qrMatrix.modules.map((row, rIdx) =>
              row.map((isDark, cIdx) =>
                isDark ? (
                  <rect
                    key={`${rIdx}-${cIdx}`}
                    x={geometry.qrBoxMm.x + cIdx * moduleSize}
                    y={geometry.qrBoxMm.y + rIdx * moduleSize}
                    width={moduleSize + 0.02}
                    height={moduleSize + 0.02}
                    fill="#000000"
                  />
                ) : null,
              ),
            )}
          </g>
        ) : (
          config.modoCalibracion && (
            <g>
              <rect
                x={geometry.qrBoxMm.x}
                y={geometry.qrBoxMm.y}
                width={geometry.qrBoxMm.width}
                height={geometry.qrBoxMm.height}
                fill="none"
                stroke="#D2D2D2"
                strokeWidth={0.22}
                strokeDasharray="1.2 1.2"
              />
              <text
                x={geometry.qrBoxMm.x + geometry.qrBoxMm.width / 2}
                y={geometry.qrBoxMm.y + geometry.qrBoxMm.height / 2}
                textAnchor="middle"
                dominantBaseline="middle"
                fontSize={2.3}
                fill="#AAAAAA"
                fontFamily="Helvetica, Arial, sans-serif"
              >
                QR DESACTIVADO
              </text>
            </g>
          )
        )}
      </g>

      {/* 3. Línea divisoria entre encabezado y cuadrícula (Y = 17% del ROI) */}
      <line
        x1={geometry.headerMm.x}
        y1={geometry.dividerYMm}
        x2={geometry.headerMm.x + geometry.headerMm.width}
        y2={geometry.dividerYMm}
        stroke="#D2D2D2"
        strokeWidth={0.25}
      />

      {/* 4. Cuadrícula de respuestas (1..N en posiciones fijas dentro de 2x30) */}
      <g className="answer-grid">
        {geometry.columns.map((col) => {
          const colQuestions = geometry.questions.filter((q) => q.columna === col.index);
          if (colQuestions.length === 0) return null;
          const maxOpts = Math.max(...colQuestions.map((q) => q.opcionesDisponibles.length));
          const headerBaselineY = geometry.gridMm.y + geometry.colHeaderHeightMm - 1.8;

          return (
            <g key={col.index}>
              <text
                x={col.numberRightXMm}
                y={headerBaselineY}
                textAnchor="end"
                fontSize={2.65}
                fontWeight={700}
                fill="#505050"
                fontFamily="Helvetica, Arial, sans-serif"
              >
                #
              </text>
              {ALL_OPTIONS.slice(0, maxOpts).map((letter, idx) => (
                <text
                  key={letter}
                  x={col.firstBubbleCenterXMm + idx * 7.5}
                  y={headerBaselineY}
                  textAnchor="middle"
                  fontSize={2.65}
                  fontWeight={700}
                  fill="#505050"
                  fontFamily="Helvetica, Arial, sans-serif"
                >
                  {letter}
                </text>
              ))}
              <line
                x1={col.xMm + 8}
                y1={geometry.gridMm.y + geometry.colHeaderHeightMm - 0.4}
                x2={col.xMm + col.widthMm - 4}
                y2={geometry.gridMm.y + geometry.colHeaderHeightMm - 0.4}
                stroke="#C8C8C8"
                strokeWidth={0.22}
              />
            </g>
          );
        })}

        {geometry.questions.map((q) => {
          const colSpec = geometry.columns[q.columna];
          const correctSet = new Set(q.respuestasCorrectas);

          return (
            <g key={q.numero}>
              {q.filaEnColumna > 0 && q.filaEnColumna % 5 === 0 && (
                <line
                  x1={colSpec.xMm + 8}
                  y1={q.rowTopMm}
                  x2={colSpec.xMm + colSpec.widthMm - 4}
                  y2={q.rowTopMm}
                  stroke="#E6E6E6"
                  strokeWidth={0.15}
                />
              )}

              <text
                x={q.numberRightXMm}
                y={q.centerYMm}
                textAnchor="end"
                dominantBaseline="central"
                fontSize={2.9}
                fontWeight={700}
                fill="#2D2D2D"
                fontFamily="Helvetica, Arial, sans-serif"
              >
                {q.numero}.
              </text>

              {q.burbujas.map((b) => {
                const isCorrect = highlightCorrectAnswers && correctSet.has(b.letra);
                return (
                  <g
                    key={b.letra}
                    onMouseEnter={() => onHoverBubble?.({ numero: q.numero, bubble: b })}
                    onMouseLeave={() => onHoverBubble?.(null)}
                    style={{ cursor: onHoverBubble ? 'crosshair' : 'default' }}
                  >
                    <circle
                      cx={b.cxMm}
                      cy={b.cyMm}
                      r={b.radiusMm}
                      fill={isCorrect ? '#DCFCE7' : '#FFFFFF'}
                      stroke={isCorrect ? '#16A34A' : BUBBLE_STROKE_COLOR}
                      strokeWidth={BUBBLE_STROKE_MM}
                    />
                    <text
                      x={b.cxMm}
                      y={b.cyMm + 0.12}
                      textAnchor="middle"
                      dominantBaseline="central"
                      fontSize={2.55}
                      fontWeight={700}
                      fill={isCorrect ? '#15803D' : BUBBLE_TEXT_COLOR}
                      fontFamily="Helvetica, Arial, sans-serif"
                      pointerEvents="none"
                    >
                      {b.letra}
                    </text>

                    {showTechnicalOverlay && (
                      <circle
                        className="no-print"
                        cx={b.cxMm}
                        cy={b.cyMm}
                        r={0.35}
                        fill="#EF4444"
                        pointerEvents="none"
                      />
                    )}
                  </g>
                );
              })}
            </g>
          );
        })}
      </g>

      {/* Pie de página discreto */}
      {totalN > 0 && (
        <text
          x={geometry.pageMm.width / 2}
          y={GRID_BOTTOM_MM + 4.2}
          textAnchor="middle"
          fontSize={2.3}
          fill="#919191"
          fontFamily="Helvetica, Arial, sans-serif"
        >
          {config.modoCalibracion
            ? `OMR Studio · Hoja de Calibración (${totalN}/${ROWS_PER_COLUMN * 2} reactivos) · Carta 215.9×279.4 mm`
            : `OMR Studio · ${totalN} reactivos · Carta 215.9×279.4 mm`}
        </text>
      )}
    </svg>
  );
};

interface SvgLabeledFieldProps {
  x: number;
  y: number;
  width: number;
  label: string;
  labelWidth: number;
  value: string;
}

const SvgLabeledField: React.FC<SvgLabeledFieldProps> = ({
  x,
  y,
  width,
  label,
  labelWidth,
  value,
}) => {
  const lineStart = x + labelWidth;
  const lineEnd = x + width;
  const trimmed = value.trim();

  return (
    <g>
      <text
        x={x}
        y={y}
        fontSize={2.65}
        fontWeight={700}
        fill="#374151"
        fontFamily="Helvetica, Arial, sans-serif"
      >
        {label}
      </text>
      <line
        x1={lineStart}
        y1={y + 0.6}
        x2={lineEnd}
        y2={y + 0.6}
        stroke="#878787"
        strokeWidth={0.24}
      />
      {trimmed && (
        <text
          x={lineStart + 0.8}
          y={y - 0.1}
          fontSize={2.75}
          fill="#111827"
          fontFamily="Helvetica, Arial, sans-serif"
        >
          {trimmed.slice(0, 18)}
        </text>
      )}
    </g>
  );
};
