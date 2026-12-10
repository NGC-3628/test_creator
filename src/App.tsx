import { useMemo, useState } from 'react';
import { ConfigPanel } from './components/ConfigPanel';
import { ManifestModal } from './components/ManifestModal';
import { PreviewPane } from './components/PreviewPane';
import { TopBar } from './components/TopBar';
import {
  buildSafeFilenamePrefix,
  downloadManifestJson,
  generateLayoutManifest,
} from './core/manifestGenerator';
import { MAX_QUESTIONS } from './core/omrConstants';
import {
  clampQuestionCount,
  computeSheetGeometry,
  getAvailableOptions,
} from './core/omrGeometry';
import { downloadSheetPdf } from './core/pdfGenerator';
import { generateQrMatrix } from './core/qrMatrix';
import type { ExamConfig, OptionCount, OptionLetter, QuestionConfig } from './types/omr';

function createInitialQuestions(defaultOptions: OptionCount): QuestionConfig[] {
  const sampleAnswers: OptionLetter[] = ['A', 'B', 'C', 'D'];
  return Array.from({ length: MAX_QUESTIONS }, (_, idx) => {
    const numero = idx + 1;
    return {
      numero,
      numOpciones: defaultOptions,
      respuestasCorrectas: numero <= 5 ? [sampleAnswers[idx % sampleAnswers.length]] : [],
    };
  });
}

const INITIAL_CONFIG: ExamConfig = {
  titulo: 'Evaluación Trimestral de Ciencias',
  tipoExamen: 'Parcial',
  grado: '3° Sec.',
  seccion: 'A',
  fecha: '',
  totalPreguntas: 30,
  opcionesPorDefecto: 4,
  modoCalibracion: false,
  incluirQr: true,
  preguntas: createInitialQuestions(4),
};

export function App() {
  const [config, setConfig] = useState<ExamConfig>(INITIAL_CONFIG);
  const [showJsonModal, setShowJsonModal] = useState(false);

  // Única fuente de verdad geométrica + matriz QR determinista + manifiesto sincronizado
  const geometry = useMemo(() => computeSheetGeometry(config), [config]);
  const qrMatrix = useMemo(() => generateQrMatrix(config), [config]);
  const manifest = useMemo(
    () => generateLayoutManifest(config, geometry, qrMatrix.payload),
    [config, geometry, qrMatrix.payload],
  );

  const answeredCount = useMemo(
    () =>
      geometry.questions.filter((q) => q.respuestasCorrectas.length > 0).length,
    [geometry.questions],
  );

  const handleUpdateField = <K extends keyof ExamConfig>(
    field: K,
    value: ExamConfig[K],
  ) => {
    setConfig((prev) => ({ ...prev, [field]: value }));
  };

  const handleChangeTotalQuestions = (rawTotal: number) => {
    const totalPreguntas = clampQuestionCount(rawTotal);
    setConfig((prev) => ({
      ...prev,
      totalPreguntas,
    }));
  };

  const handleApplyDefaultOptionsToAll = (count: OptionCount) => {
    const allowed = new Set(getAvailableOptions(count));
    setConfig((prev) => ({
      ...prev,
      opcionesPorDefecto: count,
      preguntas: prev.preguntas.map((q) => ({
        ...q,
        numOpciones: count,
        respuestasCorrectas: q.respuestasCorrectas.filter((opt) => allowed.has(opt)),
      })),
    }));
  };

  const handleChangeQuestionOptions = (numero: number, numOpciones: OptionCount) => {
    const allowed = new Set(getAvailableOptions(numOpciones));
    setConfig((prev) => ({
      ...prev,
      preguntas: prev.preguntas.map((q) =>
        q.numero === numero
          ? {
              ...q,
              numOpciones,
              // Podar respuestas correctas que ya no existen si se redujeron las opciones
              respuestasCorrectas: q.respuestasCorrectas.filter((opt) =>
                allowed.has(opt),
              ),
            }
          : q,
      ),
    }));
  };

  const handleToggleCorrectAnswer = (numero: number, letra: OptionLetter) => {
    setConfig((prev) => ({
      ...prev,
      preguntas: prev.preguntas.map((q) => {
        if (q.numero !== numero) return q;
        const exists = q.respuestasCorrectas.includes(letra);
        const nextAnswers = exists
          ? q.respuestasCorrectas.filter((a) => a !== letra)
          : [...q.respuestasCorrectas, letra].sort();
        return {
          ...q,
          respuestasCorrectas: nextAnswers,
        };
      }),
    }));
  };

  const handleClearAllAnswers = () => {
    setConfig((prev) => ({
      ...prev,
      preguntas: prev.preguntas.map((q) => ({
        ...q,
        respuestasCorrectas: [],
      })),
    }));
  };

  const handleDownloadPdf = () => {
    downloadSheetPdf(config, geometry);
  };

  const handleDownloadJson = () => {
    const prefix = buildSafeFilenamePrefix(config.titulo, config.modoCalibracion);
    downloadManifestJson(manifest, `${prefix}_layout_manifest.json`);
  };

  return (
    <div className="app-shell">
      <TopBar
        totalPreguntas={geometry.questions.length}
        answeredCount={answeredCount}
        modoCalibracion={config.modoCalibracion}
        onDownloadPdf={handleDownloadPdf}
        onDownloadJson={handleDownloadJson}
        onInspectJson={() => setShowJsonModal(true)}
        onPrint={() => window.print()}
      />

      <div className="workspace-layout">
        <ConfigPanel
          config={config}
          onUpdateField={handleUpdateField}
          onChangeTotalQuestions={handleChangeTotalQuestions}
          onApplyDefaultOptionsToAll={handleApplyDefaultOptionsToAll}
          onChangeQuestionOptions={handleChangeQuestionOptions}
          onToggleCorrectAnswer={handleToggleCorrectAnswer}
          onClearAllAnswers={handleClearAllAnswers}
        />

        <PreviewPane config={config} geometry={geometry} qrMatrix={qrMatrix} />
      </div>

      {showJsonModal && (
        <ManifestModal
          manifest={manifest}
          onClose={() => setShowJsonModal(false)}
          onDownload={handleDownloadJson}
        />
      )}
    </div>
  );
}

export default App;
