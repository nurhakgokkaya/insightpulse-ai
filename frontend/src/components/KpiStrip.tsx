import type { Dataset, ExecutiveReport, Language } from "../types";

interface KpiStripProps {
  lang: Language;
  dataset: Dataset;
  report: ExecutiveReport | null;
}

function fmtCompact(val: number): string {
  if (Math.abs(val) >= 1_000_000) return `${(val / 1_000_000).toFixed(2)}M`;
  if (Math.abs(val) >= 1_000) return val.toLocaleString("en-US", { maximumFractionDigits: 1 });
  return Number.isInteger(val) ? String(val) : val.toFixed(2);
}

export function KpiStrip({ lang, dataset, report }: KpiStripProps) {
  if (report && report.kpis.length > 0) {
    return (
      <section className="kpi-grid" aria-label="KPIs">
        {report.kpis.map((card) => (
          <div key={card.label} className="kpi-card">
            <div className="kpi-label">{card.label}</div>
            <div className="kpi-value">{card.value}</div>
            <div className="kpi-helper">{card.helper}</div>
          </div>
        ))}
      </section>
    );
  }

  const quality = dataset.profile_json.quality_score ?? 100;
  const cols = dataset.profile_json.columns ?? [];
  const numCols = cols.filter((c) => c.col_type === "integer" || c.col_type === "float");

  const cards = [
    {
      label: lang === "tr" ? "Toplam Satır" : "Total Rows",
      value: dataset.row_count.toLocaleString(),
      helper: `${dataset.col_count} ${lang === "tr" ? "sütun" : "columns"}`,
    },
    {
      label: lang === "tr" ? "Veri Kalitesi" : "Data Quality",
      value: lang === "tr" ? `%${quality.toFixed(1)}` : `${quality.toFixed(1)}%`,
      helper: lang === "tr" ? "Eksiksiz hücre oranı" : "Non-null completeness",
    },
  ];

  for (const col of numCols.slice(0, 2)) {
    const isScore = /puan|nps|score|rate|oran/i.test(col.name);
    if (isScore && col.avg_value !== null) {
      cards.push({
        label: `${lang === "tr" ? "Ort." : "Avg"} ${col.label}`,
        value: fmtCompact(col.avg_value),
        helper: `Max ${fmtCompact(Number(col.max_value ?? 0))}`,
      });
    } else if (col.sum_value !== null) {
      cards.push({
        label: `${lang === "tr" ? "Toplam" : "Total"} ${col.label}`,
        value: fmtCompact(col.sum_value),
        helper: `${lang === "tr" ? "Ort." : "Avg"} ${fmtCompact(col.avg_value ?? 0)}`,
      });
    }
  }

  return (
    <section className="kpi-grid" aria-label="KPIs">
      {cards.map((card) => (
        <div key={card.label} className="kpi-card">
          <div className="kpi-label">{card.label}</div>
          <div className="kpi-value">{card.value}</div>
          <div className="kpi-helper">{card.helper}</div>
        </div>
      ))}
    </section>
  );
}
