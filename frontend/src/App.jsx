import { useEffect, useMemo, useRef, useState } from "react";
import { analyzeDocumentStream, checkHealth } from "./api";

const STRICTNESS_OPTIONS = [
  { value: "soft", label: "мягко" },
  { value: "normal", label: "нормально" },
  { value: "strict", label: "строго" }
];

function AnalysisProgress({ message, percent, elapsed }) {
  return (
    <div className="card analysisProgress">
      <div className="progressHeader">
        <span className="progressTitle">Анализируем доклад...</span>
        <span className="progressTime">{elapsed}с</span>
      </div>
      <div className="progressBarWrap">
        <div className="progressBar" style={{ width: `${percent}%` }} />
      </div>
      <p className="progressMessage">
        <span className="stepIcon stepActive">⟳</span>
        {message}
      </p>
    </div>
  );
}

function App() {
  const [file, setFile] = useState(null);
  const [speakerName, setSpeakerName] = useState("");
  const [reportTitle, setReportTitle] = useState("");
  const [extraContext, setExtraContext] = useState("");
  const [strictness, setStrictness] = useState("normal");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [health, setHealth] = useState(null);
  const [progress, setProgress] = useState({ message: "", percent: 0 });
  const [elapsed, setElapsed] = useState(0);
  const fileInputRef = useRef(null);
  const elapsedRef = useRef(null);

  const canAnalyze = useMemo(() => Boolean(file) && !loading, [file, loading]);

  useEffect(() => {
    checkHealth().then(setHealth).catch(() => setHealth(null));
  }, []);

  const onFileSelect = (selectedFile) => {
    if (!selectedFile) return;
    setFile(selectedFile);
    setError("");
  };

  const onDrop = (event) => {
    event.preventDefault();
    if (loading) return;
    const dropped = event.dataTransfer.files?.[0];
    onFileSelect(dropped);
  };

  const onSubmit = async (event) => {
    event.preventDefault();
    if (!file) {
      setError("Выберите файл для анализа.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);
    setProgress({ message: "Подключение к серверу...", percent: 0 });
    setElapsed(0);
    elapsedRef.current = setInterval(() => setElapsed((e) => e + 1), 1000);

    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("speaker_name", speakerName);
      formData.append("report_title", reportTitle);
      formData.append("extra_context", extraContext);
      formData.append("strictness", strictness);

      const data = await analyzeDocumentStream(formData, (p) => setProgress(p));
      setResult(data);
    } catch (err) {
      setError(err.message || "Не удалось проанализировать доклад.");
    } finally {
      setLoading(false);
      clearInterval(elapsedRef.current);
    }
  };

  const resetForm = () => {
    setResult(null);
    setError("");
    setFile(null);
    setSpeakerName("");
    setReportTitle("");
    setExtraContext("");
    setStrictness("normal");
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const copyReport = async () => {
    if (!result?.markdown_report) return;
    await navigator.clipboard.writeText(result.markdown_report);
  };

  const downloadFile = (content, filename, type) => {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="page">
      <div className="container">
        <header className="header">
          <h1>AI-эксперт докладов КМУ LISA</h1>
          {health && (
            <p className="health">
              Сервер: <b>{health.status}</b>, режим: <b>{health.mode}</b>
            </p>
          )}
        </header>

        <form className="card form" onSubmit={onSubmit}>
          <label
            className={`dropzone ${file ? "active" : ""}`}
            onDragOver={(e) => e.preventDefault()}
            onDrop={onDrop}
          >
            <input
              ref={fileInputRef}
              type="file"
              onChange={(e) => onFileSelect(e.target.files?.[0])}
              hidden
            />
            <div>
              <strong>Перетащите файл сюда</strong>
              <p>или нажмите, чтобы выбрать файл (.txt, .md, .pdf, .docx, .pptx)</p>
              {file && <p className="fileName">Выбран файл: {file.name}</p>}
            </div>
          </label>

          <div className="grid">
            <label>
              Имя докладчика
              <input value={speakerName} onChange={(e) => setSpeakerName(e.target.value)} />
            </label>
            <label>
              Название доклада
              <input value={reportTitle} onChange={(e) => setReportTitle(e.target.value)} />
            </label>
          </div>

          <label>
            Дополнительный контекст
            <textarea
              rows={4}
              value={extraContext}
              onChange={(e) => setExtraContext(e.target.value)}
              placeholder="Например: курс, требования кафедры, целевая аудитория..."
            />
          </label>

          <label>
            Строгость оценки
            <select value={strictness} onChange={(e) => setStrictness(e.target.value)}>
              {STRICTNESS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <button type="submit" disabled={!canAnalyze} className="primaryBtn">
          {loading ? "Идет анализ..." : "Проанализировать доклад"}
          </button>
          {error && <p className="error">{error}</p>}
        </form>

        {loading && <AnalysisProgress message={progress.message} percent={progress.percent} elapsed={elapsed} />}

        {result && (
          <section className="results">
            <div className="card scoreCard">
              <div className="score">{result.overall_score}</div>
              <div>
                <h2>Итоговая оценка</h2>
                <p className="level">{result.level}</p>
                <p>{result.short_summary}</p>
              </div>
            </div>

            <div className="card">
              <h3>Научный разбор</h3>
              <p>{result.scientific_review}</p>
            </div>

            <div className="card">
              <h3>Критерии</h3>
              <div className="tableWrap">
                <table>
                  <thead>
                    <tr>
                      <th>Критерий</th>
                      <th>Балл</th>
                      <th>Комментарий</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.criteria.map((item) => (
                      <tr key={item.name}>
                        <td>{item.name}</td>
                        <td>{item.score}</td>
                        <td>{item.comment}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="card split">
              <div>
                <h3>Сильные стороны</h3>
                <ul>{result.strengths.map((s) => <li key={s}>{s}</li>)}</ul>
              </div>
              <div>
                <h3>Слабые стороны</h3>
                <ul>{result.weaknesses.map((w) => <li key={w}>{w}</li>)}</ul>
              </div>
            </div>

            <div className="card">
              <h3>Задания докладчику</h3>
              <ul className="tasks">
                {result.tasks_for_speaker.map((task, index) => (
                  <li key={`${task.task}-${index}`}>
                    <span className={`priority ${task.priority}`}>{task.priority}</span>
                    <b>{task.task}</b>
                    <p>Почему: {task.why}</p>
                    <p>Ожидаемый результат: {task.expected_result}</p>
                  </li>
                ))}
              </ul>
            </div>

            <div className="card">
              <h3>Вопросы для подготовки</h3>
              <ul>{result.questions_to_prepare.map((q) => <li key={q}>{q}</li>)}</ul>
            </div>

            <div className="card">
              <h3>Итоговый markdown-отчет</h3>
              <pre>{result.markdown_report}</pre>
            </div>

            <div className="actions">
              <button onClick={copyReport}>Скопировать отчет</button>
              <button
                onClick={() =>
                  downloadFile(JSON.stringify(result, null, 2), "analysis.json", "application/json")
                }
              >
                Скачать JSON
              </button>
              <button onClick={() => downloadFile(result.markdown_report, "analysis.md", "text/markdown")}>
                Скачать Markdown
              </button>
              <button onClick={resetForm}>Новый анализ</button>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}

export default App;
