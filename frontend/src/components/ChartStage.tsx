import { useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Check, Code2, Copy, Download, Lightbulb, Table2 } from "lucide-react";

import { api } from "../lib/api";
import { copy } from "../lib/i18n";
import type { Analysis, ChartKind, Language } from "../types";

const PALETTE = ["#1D4ED8", "#0F766E", "#D97706", "#7C3AED", "#BE123C", "#0284C7", "#475569", "#059669"];

interface ChartStageProps {
  lang: Language;
  analysis: Analysis;
}

function renderBoldText(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    return <span key={i}>{part}</span>;
  });
}

export function ChartStage({ lang, analysis }: ChartStageProps) {
  const t = copy[lang];
  const initialKind: ChartKind =
    analysis.chart_type === "line" ||
    analysis.chart_type === "area" ||
    analysis.chart_type === "pie" ||
    analysis.chart_type === "table"
      ? analysis.chart_type
      : "bar";

  const [view, setView] = useState<"chart" | "table" | "sql">(
    initialKind === "table" ? "table" : "chart"
  );
  const [chartKind, setChartKind] = useState<Exclude<ChartKind, "table">>(
    initialKind === "table" ? "bar" : initialKind
  );
  const [copied, setCopied] = useState(false);

  const xKey = analysis.x_key ?? analysis.result_columns[0] ?? "";
  const yKey = analysis.y_key ?? analysis.result_columns[1] ?? "";
  const hasChartData =
    Boolean(xKey && yKey) &&
    analysis.result_rows.length > 0 &&
    analysis.result_rows.some((r) => typeof r[yKey] === "number");

  const handleCopySql = async () => {
    try {
      await navigator.clipboard.writeText(analysis.sql_query);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  const renderChart = () => {
    if (!hasChartData) {
      return <p className="help-text">{t.noNumeric}</p>;
    }
    const rows = analysis.result_rows.map((r) => ({
      ...r,
      [xKey]: String(r[xKey] ?? ""),
      [yKey]: Number(r[yKey] ?? 0),
    }));

    return (
      <div className="chart-box">
        <ResponsiveContainer width="100%" height="100%">
          {chartKind === "bar" ? (
            <BarChart data={rows} margin={{ top: 8, right: 16, left: 6, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey={xKey} tick={{ fontSize: 12, fill: "#475569" }} interval={0} angle={rows.length > 6 ? -20 : 0} textAnchor={rows.length > 6 ? "end" : "middle"} height={rows.length > 6 ? 56 : 30} />
              <YAxis tick={{ fontSize: 12, fill: "#475569" }} width={70} />
              <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }} />
              <Bar dataKey={yKey} fill="#1D4ED8" radius={[6, 6, 0, 0]} />
            </BarChart>
          ) : chartKind === "line" ? (
            <LineChart data={rows} margin={{ top: 8, right: 16, left: 6, bottom: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey={xKey} tick={{ fontSize: 12, fill: "#475569" }} />
              <YAxis tick={{ fontSize: 12, fill: "#475569" }} width={70} />
              <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }} />
              <Line type="monotone" dataKey={yKey} stroke="#1D4ED8" strokeWidth={2.5} dot={{ r: 4, fill: "#1D4ED8" }} />
            </LineChart>
          ) : chartKind === "area" ? (
            <AreaChart data={rows} margin={{ top: 8, right: 16, left: 6, bottom: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey={xKey} tick={{ fontSize: 12, fill: "#475569" }} />
              <YAxis tick={{ fontSize: 12, fill: "#475569" }} width={70} />
              <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }} />
              <Area type="monotone" dataKey={yKey} stroke="#1D4ED8" fill="rgba(29, 78, 216, 0.14)" strokeWidth={2} />
            </AreaChart>
          ) : (
            <PieChart>
              <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #E2E8F0", fontSize: 12 }} />
              <Pie
                data={rows}
                dataKey={yKey}
                nameKey={xKey}
                cx="50%"
                cy="50%"
                outerRadius={115}
                label={({ name, percent }) => `${String(name ?? "")} (${Math.round((percent ?? 0) * 100)}%)`}
              >
                {rows.map((_, idx) => (
                  <Cell key={idx} fill={PALETTE[idx % PALETTE.length]} />
                ))}
              </Pie>
            </PieChart>
          )}
        </ResponsiveContainer>
      </div>
    );
  };

  return (
    <section className="stage-card">
      <div className="stage-header">
        <div>
          <h3 className="stage-title">{analysis.title}</h3>
          <span className="ds-sub">{analysis.question}</span>
        </div>

        <div className="stage-controls">
          {view === "chart" && hasChartData && (
            <div className="tab-group" role="group" aria-label="Chart type">
              {(["bar", "line", "area", "pie"] as const).map((kind) => (
                <button
                  key={kind}
                  type="button"
                  className={`tab-btn ${chartKind === kind ? "active" : ""}`}
                  onClick={() => setChartKind(kind)}
                >
                  {kind.toUpperCase()}
                </button>
              ))}
            </div>
          )}

          <div className="tab-group" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={view === "chart"}
              className={`tab-btn ${view === "chart" ? "active" : ""}`}
              onClick={() => setView("chart")}
            >
              {t.viewChart}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={view === "table"}
              className={`tab-btn ${view === "table" ? "active" : ""}`}
              onClick={() => setView("table")}
            >
              <Table2 size={13} />
              {t.viewTable}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={view === "sql"}
              className={`tab-btn ${view === "sql" ? "active" : ""}`}
              onClick={() => setView("sql")}
            >
              <Code2 size={13} />
              {t.viewSql}
            </button>
          </div>

          <a
            className="btn"
            href={api.exportCsvUrl(analysis.id)}
            style={{ textDecoration: "none", padding: "5px 10px", fontSize: "0.75rem" }}
          >
            <Download size={13} />
            {t.exportCsv}
          </a>
        </div>
      </div>

      <div className="stage-body">
        {view === "chart" && renderChart()}

        {view === "table" && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  {analysis.result_columns.map((col) => (
                    <th key={col}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {analysis.result_rows.map((row, rIdx) => (
                  <tr key={rIdx}>
                    {analysis.result_columns.map((col) => (
                      <td key={col}>{row[col] === null || row[col] === undefined ? "—" : String(row[col])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {view === "sql" && (
          <div className="sql-wrap">
            <button
              type="button"
              className="btn sql-copy-btn"
              style={{ fontSize: "0.74rem", padding: "4px 9px" }}
              onClick={handleCopySql}
            >
              {copied ? <Check size={13} /> : <Copy size={13} />}
              {copied ? t.copied : t.copySql}
            </button>
            <pre className="sql-code">{analysis.sql_query}</pre>
          </div>
        )}

        {analysis.insight_text && (
          <div className="insight-box">
            <div className="insight-label">
              <Lightbulb size={13} />
              {t.insightLabel}
            </div>
            <div>{renderBoldText(analysis.insight_text)}</div>
          </div>
        )}
      </div>
    </section>
  );
}
