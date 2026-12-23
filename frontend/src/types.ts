export type Language = "tr" | "en";

export type ChartKind = "bar" | "line" | "area" | "pie" | "table";

export interface HealthInfo {
  status: string;
  database_backend: string;
  has_server_gemini_key: boolean;
  model: string;
}

export interface SampleDatasetInfo {
  id: string;
  name: string;
  language: "tr" | "en";
  description: string;
  row_count: number;
}

export interface ColumnSchema {
  name: string;
  label: string;
  col_type: "integer" | "float" | "date" | "text";
}

export interface ColumnProfile {
  name: string;
  label: string;
  col_type: "integer" | "float" | "date" | "text";
  null_count: number;
  completeness_pct: number;
  distinct_count: number;
  min_value: number | string | null;
  max_value: number | string | null;
  avg_value: number | null;
  sum_value: number | null;
  top_values: Array<{ value: string; count: number }>;
}

export interface Dataset {
  id: string;
  name: string;
  file_name: string;
  table_name: string;
  row_count: number;
  col_count: number;
  schema_json: ColumnSchema[];
  profile_json: {
    quality_score?: number;
    columns?: ColumnProfile[];
    suggested_questions?: { tr?: string[]; en?: string[] };
  };
  created_at: string;
}

export interface DatasetDetail extends Dataset {
  preview_rows: Array<Record<string, unknown>>;
}

export interface Analysis {
  id: string;
  dataset_id: string;
  question: string;
  title: string;
  sql_query: string;
  chart_type: string;
  x_key: string | null;
  y_key: string | null;
  result_columns: string[];
  result_rows: Array<Record<string, unknown>>;
  insight_text: string;
  mode: string;
  created_at: string;
}

export interface KpiCard {
  label: string;
  value: string;
  helper: string;
}

export interface ExecutiveReport {
  dataset_name: string;
  quality_score: number;
  kpis: KpiCard[];
  breakdown_title: string;
  breakdown_x_key: string | null;
  breakdown_y_key: string | null;
  breakdown_rows: Array<Record<string, unknown>>;
  insights: string[];
  mode: string;
}
