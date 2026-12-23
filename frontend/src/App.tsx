import { useCallback, useEffect, useState } from "react";
import { BarChart3, FileSpreadsheet, Menu, Settings, Sparkles, Trash2, X } from "lucide-react";

import { ChartStage } from "./components/ChartStage";
import { KpiStrip } from "./components/KpiStrip";
import { QueryBar } from "./components/QueryBar";
import { SettingsModal } from "./components/SettingsModal";
import { Sidebar } from "./components/Sidebar";
import { api } from "./lib/api";
import { copy } from "./lib/i18n";
import type {
  Analysis,
  Dataset,
  DatasetDetail,
  ExecutiveReport,
  HealthInfo,
  Language,
  SampleDatasetInfo,
} from "./types";

const SESSION_KEY_STORAGE = "insightpulse_session_gemini_key";

export default function App() {
  const [lang, setLang] = useState<Language>("tr");
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [samples, setSamples] = useState<SampleDatasetInfo[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [activeDataset, setActiveDataset] = useState<DatasetDetail | null>(null);
  const [analyses, setAnalyses] = useState<Analysis[]>([]);
  const [activeAnalysis, setActiveAnalysis] = useState<Analysis | null>(null);
  const [report, setReport] = useState<ExecutiveReport | null>(null);

  const [sessionApiKey, setSessionApiKey] = useState<string>(
    () => window.sessionStorage.getItem(SESSION_KEY_STORAGE) ?? ""
  );

  const [uploading, setUploading] = useState(false);
  const [querying, setQuerying] = useState(false);
  const [reporting, setReporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showSettings, setShowSettings] = useState(false);

  const t = copy[lang];
  const hasActiveKey = Boolean(sessionApiKey.trim() || health?.has_server_gemini_key);

  const loadDatasetContext = useCallback(async (datasetId: string) => {
    const [detail, list] = await Promise.all([
      api.getDataset(datasetId),
      api.listAnalyses(datasetId),
    ]);
    setActiveDataset(detail);
    setAnalyses(list);
    setActiveAnalysis(list[0] ?? null);
    setReport(null);
  }, []);

  const refreshDatasets = useCallback(async () => {
    const list = await api.listDatasets();
    setDatasets(list);
    return list;
  }, []);

  useEffect(() => {
    Promise.all([api.health(), api.samples(), api.listDatasets()])
      .then(([h, s, dsList]) => {
        setHealth(h);
        setSamples(s);
        setDatasets(dsList);
        if (dsList.length > 0) {
          return loadDatasetContext(dsList[0].id);
        }
        return undefined;
      })
      .catch((err: Error) => setError(err.message));
  }, [loadDatasetContext]);

  const handleSaveKey = (key: string) => {
    setSessionApiKey(key);
    if (key) window.sessionStorage.setItem(SESSION_KEY_STORAGE, key);
    else window.sessionStorage.removeItem(SESSION_KEY_STORAGE);
  };

  const handleUploadFile = async (file: File) => {
    try {
      setError(null);
      setUploading(true);
      const created = await api.uploadDataset(file);
      await refreshDatasets();
      await loadDatasetContext(created.id);
      setSidebarOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setUploading(false);
    }
  };

  const handleImportSample = async (sampleId: string) => {
    try {
      setError(null);
      setUploading(true);
      const created = await api.importSample(sampleId);
      await refreshDatasets();
      await loadDatasetContext(created.id);
      setSidebarOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteDataset = async (id: string) => {
    try {
      setError(null);
      await api.deleteDataset(id);
      const remaining = await refreshDatasets();
      if (activeDataset?.id === id) {
        if (remaining.length > 0) {
          await loadDatasetContext(remaining[0].id);
        } else {
          setActiveDataset(null);
          setAnalyses([]);
          setActiveAnalysis(null);
          setReport(null);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const handleRunQuery = async (question: string) => {
    if (!activeDataset) return;
    try {
      setError(null);
      setQuerying(true);
      const created = await api.runQuery(activeDataset.id, question, lang, sessionApiKey);
      setAnalyses((prev) => [created, ...prev]);
      setActiveAnalysis(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setQuerying(false);
    }
  };

  const handleGenerateReport = async () => {
    if (!activeDataset) return;
    try {
      setError(null);
      setReporting(true);
      const result = await api.generateReport(activeDataset.id, lang, sessionApiKey);
      setReport(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setReporting(false);
    }
  };

  const handleClearAnalyses = async () => {
    if (!activeDataset) return;
    try {
      setError(null);
      await api.clearAnalyses(activeDataset.id);
      setAnalyses([]);
      setActiveAnalysis(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const suggestedPrompts =
    activeDataset?.profile_json.suggested_questions?.[lang] ??
    activeDataset?.profile_json.suggested_questions?.tr ??
    [];

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <button
            type="button"
            className="btn btn-ghost btn-icon mobile-menu-btn"
            aria-label={t.menu}
            onClick={() => setSidebarOpen((v) => !v)}
          >
            <Menu size={18} />
          </button>
          <div className="brand-mark" aria-hidden="true">
            <BarChart3 size={18} />
          </div>
          <div>
            <h1 className="brand-title">InsightPulse</h1>
            <span className="brand-subtitle">{t.subtitle}</span>
          </div>
        </div>

        <div className="topbar-actions">
          <div className="lang-toggle" role="group" aria-label="Language">
            <button
              type="button"
              className={`lang-btn ${lang === "tr" ? "active" : ""}`}
              onClick={() => setLang("tr")}
            >
              TR
            </button>
            <button
              type="button"
              className={`lang-btn ${lang === "en" ? "active" : ""}`}
              onClick={() => setLang("en")}
            >
              EN
            </button>
          </div>
          <button
            id="btn-open-settings"
            type="button"
            className="btn"
            onClick={() => setShowSettings(true)}
          >
            <Settings size={14} />
            <span>{t.settings}</span>
          </button>
        </div>
      </header>

      <div className="workspace">
        <Sidebar
          lang={lang}
          isOpen={sidebarOpen}
          datasets={datasets}
          activeDataset={activeDataset}
          samples={samples}
          uploading={uploading}
          onUploadFile={handleUploadFile}
          onImportSample={handleImportSample}
          onSelectDataset={(id) => {
            loadDatasetContext(id).catch((err: Error) => setError(err.message));
            setSidebarOpen(false);
          }}
          onDeleteDataset={handleDeleteDataset}
        />

        <main className="main-pane">
          <div className="main-inner">
            {error && (
              <div className="alert-banner" role="alert">
                <span>
                  <strong>{t.errorPrefix}:</strong> {error}
                </span>
                <button
                  type="button"
                  className="btn btn-ghost btn-icon"
                  aria-label={t.close}
                  onClick={() => setError(null)}
                >
                  <X size={14} />
                </button>
              </div>
            )}

            {!activeDataset ? (
              <section className="empty-state">
                <BarChart3 size={36} color="#1D4ED8" />
                <h2>{t.emptyTitle}</h2>
                <p>{t.emptyBody}</p>
                <div className="empty-sample-grid">
                  {samples.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      className="sample-btn"
                      disabled={uploading}
                      onClick={() => handleImportSample(s.id)}
                    >
                      <FileSpreadsheet size={16} color="#1D4ED8" style={{ flexShrink: 0, marginTop: 2 }} />
                      <div>
                        <div className="sample-title">{s.name}</div>
                        <div className="sample-meta">
                          {s.language.toUpperCase()} • {s.row_count} {t.rows}
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              </section>
            ) : (
              <>
                <div className="workspace-head">
                  <div>
                    <h2 className="ds-heading">{activeDataset.name}</h2>
                    <div className="ds-sub">
                      {activeDataset.file_name} • {activeDataset.row_count} {t.rows} •{" "}
                      {activeDataset.col_count} {t.cols}
                    </div>
                  </div>
                  <span className={`mode-chip ${hasActiveKey ? "ai" : ""}`}>
                    <Sparkles size={12} />
                    {hasActiveKey ? t.modeAi : t.modeLocal}
                  </span>
                </div>

                <KpiStrip lang={lang} dataset={activeDataset} report={report} />

                <QueryBar
                  lang={lang}
                  suggestedPrompts={suggestedPrompts}
                  querying={querying}
                  reporting={reporting}
                  onRunQuery={handleRunQuery}
                  onGenerateReport={handleGenerateReport}
                />

                {report && (
                  <section className="stage-card">
                    <div className="stage-header">
                      <h3 className="stage-title">{t.reportTitle}</h3>
                      <button
                        type="button"
                        className="btn btn-ghost btn-icon"
                        aria-label={t.close}
                        onClick={() => setReport(null)}
                      >
                        <X size={15} />
                      </button>
                    </div>
                    <div className="stage-body">
                      <span className="section-label">{t.keyTakeaways}</span>
                      <ul className="report-insights">
                        {report.insights.map((line, idx) => (
                          <li key={idx}>{line.replace(/\*\*/g, "")}</li>
                        ))}
                      </ul>
                    </div>
                  </section>
                )}

                {activeAnalysis ? (
                  <ChartStage key={activeAnalysis.id} lang={lang} analysis={activeAnalysis} />
                ) : (
                  <section className="stage-card">
                    <div className="stage-header">
                      <h3 className="stage-title">{t.previewTitle}</h3>
                    </div>
                    <div className="stage-body">
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              {activeDataset.schema_json.map((col) => (
                                <th key={col.name}>{col.name}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {activeDataset.preview_rows.map((row, idx) => (
                              <tr key={idx}>
                                {activeDataset.schema_json.map((col) => (
                                  <td key={col.name}>
                                    {row[col.name] === null || row[col.name] === undefined
                                      ? "—"
                                      : String(row[col.name])}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <p className="help-text" style={{ marginTop: 10 }}>
                        {t.noAnalyses}
                      </p>
                    </div>
                  </section>
                )}

                {analyses.length > 0 && (
                  <section>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        marginBottom: 8,
                      }}
                    >
                      <span className="section-label" style={{ margin: 0 }}>
                        {t.history} ({analyses.length})
                      </span>
                      <button
                        type="button"
                        className="btn btn-ghost"
                        style={{ fontSize: "0.75rem", padding: "4px 8px" }}
                        onClick={handleClearAnalyses}
                      >
                        <Trash2 size={13} />
                        {t.clearHistory}
                      </button>
                    </div>
                    <div className="history-list">
                      {analyses.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          className={`history-btn ${activeAnalysis?.id === item.id ? "active" : ""}`}
                          onClick={() => setActiveAnalysis(item)}
                        >
                          <span style={{ fontWeight: 600 }}>{item.title}</span>
                          <span className="type-badge">{item.chart_type}</span>
                        </button>
                      ))}
                    </div>
                  </section>
                )}
              </>
            )}
          </div>
        </main>
      </div>

      {showSettings && (
        <SettingsModal
          lang={lang}
          currentKey={sessionApiKey}
          hasServerKey={Boolean(health?.has_server_gemini_key)}
          onClose={() => setShowSettings(false)}
          onSaveKey={handleSaveKey}
        />
      )}
    </div>
  );
}
