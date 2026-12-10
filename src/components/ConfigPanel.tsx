import React from 'react';
import { QrCode, SlidersHorizontal, Wrench } from 'lucide-react';
import { MAX_QUESTIONS } from '../core/omrConstants';
import { QuestionEditor } from './QuestionEditor';
import type { ExamConfig, OptionCount, OptionLetter } from '../types/omr';

interface ConfigPanelProps {
  config: ExamConfig;
  onUpdateField: <K extends keyof ExamConfig>(field: K, value: ExamConfig[K]) => void;
  onChangeTotalQuestions: (total: number) => void;
  onApplyDefaultOptionsToAll: (count: OptionCount) => void;
  onChangeQuestionOptions: (numero: number, numOpciones: OptionCount) => void;
  onToggleCorrectAnswer: (numero: number, letra: OptionLetter) => void;
  onClearAllAnswers: () => void;
}

const QUESTION_PRESETS = [10, 20, 25, 30, 50, 60];
const EXAM_TYPE_PRESETS = ['Parcial', 'Final', 'Diagnóstico', 'Simulacro', 'Quiz'];

export const ConfigPanel: React.FC<ConfigPanelProps> = ({
  config,
  onUpdateField,
  onChangeTotalQuestions,
  onApplyDefaultOptionsToAll,
  onChangeQuestionOptions,
  onToggleCorrectAnswer,
  onClearAllAnswers,
}) => {
  const activeQuestions = config.preguntas.slice(0, config.totalPreguntas);

  return (
    <aside className="config-panel no-print" aria-label="Configuración del examen OMR">
      <section className="panel-section">
        <div className="section-title-row">
          <SlidersHorizontal size={15} />
          <h2 className="section-title">Datos del Examen</h2>
        </div>

        <div className="form-grid">
          <div className="field field-full">
            <label htmlFor="exam-title">Título del Examen</label>
            <input
              id="exam-title"
              type="text"
              value={config.titulo}
              onChange={(e) => onUpdateField('titulo', e.target.value)}
              placeholder="Ej. Evaluación Trimestral de Matemáticas"
            />
          </div>

          <div className="field">
            <label htmlFor="exam-type">Tipo de Examen</label>
            <input
              id="exam-type"
              type="text"
              list="exam-type-options"
              value={config.tipoExamen}
              onChange={(e) => onUpdateField('tipoExamen', e.target.value)}
              placeholder="Parcial / Final"
            />
            <datalist id="exam-type-options">
              {EXAM_TYPE_PRESETS.map((preset) => (
                <option key={preset} value={preset} />
              ))}
            </datalist>
          </div>

          <div className="field">
            <label htmlFor="exam-date">Fecha (opcional)</label>
            <input
              id="exam-date"
              type="text"
              value={config.fecha}
              onChange={(e) => onUpdateField('fecha', e.target.value)}
              placeholder="YYYY-MM-DD o vacío"
            />
          </div>

          <div className="field">
            <label htmlFor="exam-grade">Grado</label>
            <input
              id="exam-grade"
              type="text"
              value={config.grado}
              onChange={(e) => onUpdateField('grado', e.target.value)}
              placeholder="Ej. 3° Sec."
            />
          </div>

          <div className="field">
            <label htmlFor="exam-section">Sección</label>
            <input
              id="exam-section"
              type="text"
              value={config.seccion}
              onChange={(e) => onUpdateField('seccion', e.target.value)}
              placeholder="Ej. A"
            />
          </div>
        </div>
      </section>

      <section className="panel-section">
        <div className="section-title-row">
          <h2 className="section-title">Cuadrícula y Opciones OMR</h2>
          <span className="pill-subtle">2 col × 30 filas máx.</span>
        </div>

        <div className="field">
          <div className="field-label-inline">
            <label htmlFor="question-count-range">Cantidad de Preguntas (N)</label>
            <input
              id="question-count-input"
              type="number"
              min={1}
              max={MAX_QUESTIONS}
              value={config.totalPreguntas}
              onChange={(e) => onChangeTotalQuestions(Number(e.target.value))}
              className="number-compact"
              aria-label="Cantidad exacta de preguntas"
            />
          </div>

          <input
            id="question-count-range"
            type="range"
            min={1}
            max={MAX_QUESTIONS}
            value={config.totalPreguntas}
            onChange={(e) => onChangeTotalQuestions(Number(e.target.value))}
          />

          <div className="preset-row">
            {QUESTION_PRESETS.map((n) => (
              <button
                key={n}
                type="button"
                className={`preset-btn ${config.totalPreguntas === n ? 'is-selected' : ''}`}
                onClick={() => onChangeTotalQuestions(n)}
              >
                {n}
              </button>
            ))}
          </div>
        </div>

        <div className="field">
          <label>Opciones por defecto</label>
          <div className="segmented-control">
            {([2, 3, 4, 5] as OptionCount[]).map((cnt) => (
              <button
                key={cnt}
                type="button"
                className={`seg-btn ${config.opcionesPorDefecto === cnt ? 'is-active' : ''}`}
                onClick={() => onUpdateField('opcionesPorDefecto', cnt)}
              >
                A–{String.fromCharCode(64 + cnt)}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn-apply-all"
            onClick={() => onApplyDefaultOptionsToAll(config.opcionesPorDefecto)}
          >
            Aplicar A–{String.fromCharCode(64 + config.opcionesPorDefecto)} a las{' '}
            {config.totalPreguntas} preguntas
          </button>
        </div>
      </section>

      <section className="panel-section">
        <div className="section-title-row">
          <Wrench size={15} />
          <h2 className="section-title">Calibración OMR y Código QR</h2>
        </div>

        <label className="toggle-card">
          <div>
            <div className="toggle-title">Modo Prueba / Calibración OMR</div>
            <div className="toggle-desc">
              Genera hoja de prueba con los 4 marcadores fiduciales y rejilla activa para validar OpenCV.
            </div>
          </div>
          <input
            type="checkbox"
            checked={config.modoCalibracion}
            onChange={(e) => onUpdateField('modoCalibracion', e.target.checked)}
          />
        </label>

        <label className="toggle-card">
          <div>
            <div className="toggle-title-inline">
              <QrCode size={14} />
              <span>Incluir Código QR (28 × 28 mm)</span>
            </div>
            <div className="toggle-desc">
              Al desactivar, el espacio queda reservado sin mover el resto de la hoja (Δ = 0.00 mm).
            </div>
          </div>
          <input
            type="checkbox"
            checked={config.incluirQr}
            onChange={(e) => onUpdateField('incluirQr', e.target.checked)}
          />
        </label>
      </section>

      <QuestionEditor
        questions={activeQuestions}
        onChangeQuestionOptions={onChangeQuestionOptions}
        onToggleCorrectAnswer={onToggleCorrectAnswer}
        onClearAllAnswers={onClearAllAnswers}
      />
    </aside>
  );
};
