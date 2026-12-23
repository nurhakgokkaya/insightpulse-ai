import type {
  Analysis,
  Dataset,
  DatasetDetail,
  ExecutiveReport,
  HealthInfo,
  Language,
  SampleDatasetInfo,
} from "../types";

const BASE = "/api";

function headersWithKey(apiKey: string, extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...extra };
  const trimmed = apiKey.trim();
  if (trimmed) {
    headers["X-Gemini-Api-Key"] = trimmed;
  }
  return headers;
}

async function handleResponse<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const data = (await resp.json()) as { detail?: string };
      if (data.detail) msg = data.detail;
    } catch {
      // keep default
    }
    throw new Error(msg);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}

export const api = {
  health: () => fetch(`${BASE}/health`).then((r) => handleResponse<HealthInfo>(r)),

  samples: () => fetch(`${BASE}/samples`).then((r) => handleResponse<SampleDatasetInfo[]>(r)),

  listDatasets: () => fetch(`${BASE}/datasets`).then((r) => handleResponse<Dataset[]>(r)),

  getDataset: (id: string) =>
    fetch(`${BASE}/datasets/${encodeURIComponent(id)}`).then((r) =>
      handleResponse<DatasetDetail>(r)
    ),

  uploadDataset: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return fetch(`${BASE}/datasets/upload`, {
      method: "POST",
      body: form,
    }).then((r) => handleResponse<Dataset>(r));
  },

  importSample: (sampleId: string) =>
    fetch(`${BASE}/datasets/sample`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sample_id: sampleId }),
    }).then((r) => handleResponse<Dataset>(r)),

  deleteDataset: (id: string) =>
    fetch(`${BASE}/datasets/${encodeURIComponent(id)}`, { method: "DELETE" }).then((r) =>
      handleResponse<void>(r)
    ),

  listAnalyses: (datasetId: string) =>
    fetch(`${BASE}/datasets/${encodeURIComponent(datasetId)}/analyses`).then((r) =>
      handleResponse<Analysis[]>(r)
    ),

  clearAnalyses: (datasetId: string) =>
    fetch(`${BASE}/datasets/${encodeURIComponent(datasetId)}/analyses`, {
      method: "DELETE",
    }).then((r) => handleResponse<void>(r)),

  runQuery: (datasetId: string, question: string, lang: Language, apiKey: string) =>
    fetch(`${BASE}/datasets/${encodeURIComponent(datasetId)}/query`, {
      method: "POST",
      headers: headersWithKey(apiKey, { "Content-Type": "application/json" }),
      body: JSON.stringify({ question, lang }),
    }).then((r) => handleResponse<Analysis>(r)),

  generateReport: (datasetId: string, lang: Language, apiKey: string) =>
    fetch(`${BASE}/datasets/${encodeURIComponent(datasetId)}/report?lang=${lang}`, {
      method: "POST",
      headers: headersWithKey(apiKey),
    }).then((r) => handleResponse<ExecutiveReport>(r)),

  exportCsvUrl: (analysisId: string) => `${BASE}/analyses/${encodeURIComponent(analysisId)}/export.csv`,
};
