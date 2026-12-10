import React from 'react';
import { Check, Eraser } from 'lucide-react';
import { getAvailableOptions } from '../core/omrGeometry';
import type { OptionCount, OptionLetter, QuestionConfig } from '../types/omr';

interface QuestionEditorProps {
  questions: QuestionConfig[];
  onChangeQuestionOptions: (numero: number, numOpciones: OptionCount) => void;
  onToggleCorrectAnswer: (numero: number, letra: OptionLetter) => void;
  onClearAllAnswers: () => void;
}

const OPTION_COUNTS: OptionCount[] = [2, 3, 4, 5];

export const QuestionEditor: React.FC<QuestionEditorProps> = ({
  questions,
  onChangeQuestionOptions,
  onToggleCorrectAnswer,
  onClearAllAnswers,
}) => {
  const answeredCount = questions.filter((q) => q.respuestasCorrectas.length > 0).length;

  return (
    <section className="panel-section">
      <div className="section-header-row">
        <div>
          <h2 className="section-title">Preguntas y Clave Correcta (1–{questions.length})</h2>
          <p className="section-hint">
            Ajusta opciones por reactivo (A–B hasta A–E) y marca una o varias respuestas correctas.
          </p>
        </div>
        <button
          type="button"
          className="btn-link-danger"
          onClick={onClearAllAnswers}
          disabled={answeredCount === 0}
          title="Limpiar todas las respuestas correctas seleccionadas"
        >
          <Eraser size={13} />
          <span>Limpiar ({answeredCount})</span>
        </button>
      </div>

      <div className="question-list" role="list">
        {questions.map((q) => {
          const available = getAvailableOptions(q.numOpciones);
          const colLabel = q.numero <= 30 ? 'C1' : 'C2';

          return (
            <div key={q.numero} className="question-row" role="listitem">
              <div className="question-meta">
                <span className="q-num">#{q.numero}</span>
                <span className="q-col-tag">{colLabel}</span>
              </div>

              <label className="q-opt-select-wrap" aria-label={`Opciones pregunta ${q.numero}`}>
                <select
                  className="q-opt-select"
                  value={q.numOpciones}
                  onChange={(e) =>
                    onChangeQuestionOptions(q.numero, Number(e.target.value) as OptionCount)
                  }
                >
                  {OPTION_COUNTS.map((cnt) => (
                    <option key={cnt} value={cnt}>
                      A–{String.fromCharCode(64 + cnt)}
                    </option>
                  ))}
                </select>
              </label>

              <div className="q-answer-pills" role="group" aria-label={`Respuestas pregunta ${q.numero}`}>
                {available.map((letter) => {
                  const active = q.respuestasCorrectas.includes(letter);
                  return (
                    <button
                      key={letter}
                      type="button"
                      className={`answer-pill ${active ? 'is-active' : ''}`}
                      onClick={() => onToggleCorrectAnswer(q.numero, letter)}
                      aria-pressed={active}
                      title={`Marcar ${letter} como respuesta correcta`}
                    >
                      <span>{letter}</span>
                      {active && <Check size={10} strokeWidth={3} />}
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
