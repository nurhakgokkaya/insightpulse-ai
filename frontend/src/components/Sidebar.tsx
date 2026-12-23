import { useState, type DragEvent } from "react";
import { Database, FileSpreadsheet, Trash2, UploadCloud } from "lucide-react";

import { copy } from "../lib/i18n";
import type { Dataset, Language, SampleDatasetInfo } from "../types";

interface SidebarProps {
  lang: Language;
  isOpen: boolean;
  datasets: Dataset[];
  activeDataset: Dataset | null;
  samples: SampleDatasetInfo[];
  uploading: boolean;
  onUploadFile: (file: File) => void;
  onImportSample: (sampleId: string) => void;
  onSelectDataset: (id: string) => void;
  onDeleteDataset: (id: string) => void;
}

export function Sidebar({
  lang,
  isOpen,
  datasets,
  activeDataset,
  samples,
  uploading,
  onUploadFile,
  onImportSample,
  onSelectDataset,
  onDeleteDataset,
}: SidebarProps) {
  const t = copy[lang];
  const [dragging, setDragging] = useState(false);

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) onUploadFile(file);
  };

  return (
    <aside className={`sidebar ${isOpen ? "open" : ""}`} aria-label={t.datasets}>
      <section>
        <span className="section-label">{t.datasets}</span>
        <div
          className={`dropzone ${dragging ? "dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          <input
            id="dataset-file-input"
            className="dropzone-input"
            type="file"
            accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            disabled={uploading}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) onUploadFile(file);
              e.target.value = "";
            }}
          />
          {uploading ? <span className="spinner" /> : <UploadCloud size={20} color="#1D4ED8" />}
          <span className="dropzone-title">{uploading ? t.uploading : t.dropTitle}</span>
          {!uploading && <span className="dropzone-hint">{t.dropHint}</span>}
        </div>
      </section>

      {datasets.length > 0 && (
        <section>
          <span className="section-label">
            {t.datasets} ({datasets.length})
          </span>
          <div className="dataset-list">
            {datasets.map((ds) => (
              <div
                key={ds.id}
                className={`ds-item ${activeDataset?.id === ds.id ? "active" : ""}`}
              >
                <button
                  type="button"
                  className="ds-item-btn"
                  onClick={() => onSelectDataset(ds.id)}
                >
                  <div className="ds-item-name">{ds.name}</div>
                  <div className="ds-item-meta">
                    {ds.row_count} {t.rows} • {ds.col_count} {t.cols}
                  </div>
                </button>
                <button
                  type="button"
                  className="del-btn"
                  title={t.deleteDataset}
                  aria-label={`${t.deleteDataset}: ${ds.name}`}
                  onClick={() => onDeleteDataset(ds.id)}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      <section>
        <span className="section-label">{t.samples}</span>
        <div className="sample-list">
          {samples.map((s) => (
            <button
              key={s.id}
              type="button"
              className="sample-btn"
              disabled={uploading}
              onClick={() => onImportSample(s.id)}
            >
              <FileSpreadsheet
                size={16}
                color="#1D4ED8"
                style={{ marginTop: 2, flexShrink: 0 }}
              />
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

      {activeDataset && (
        <section>
          <span className="section-label" style={{ display: "flex", alignItems: "center", gap: 5 }}>
            <Database size={12} />
            {t.schema}
          </span>
          <div className="schema-list">
            {(activeDataset.profile_json.columns ?? []).map((col) => (
              <div key={col.name} className="schema-row" title={`${col.label} — ${col.completeness_pct}% ${t.completeness}`}>
                <span className="schema-col-name">{col.name}</span>
                <span className={`type-badge ${col.col_type}`}>{col.col_type}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </aside>
  );
}
