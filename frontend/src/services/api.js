// ── UPDATE THESE URLs AS NEEDED ──
const CONVERT_URL = 'https://uncheckable-decurrently-neomi.ngrok-free.dev/convert/mock';
const MATCH_URL   = 'https://helianthaceous-mindi-accusably.ngrok-free.dev/match';
export const PREDICT_URL = 'https://531a-165-91-10-247.ngrok-free.app/predict';
export const TRENDS_URL  = 'https://uncheckable-decurrently-neomi.ngrok-free.dev/predict/growth';

const NGROK_HEADERS = { 'ngrok-skip-browser-warning': 'true' };

const DATASET_COLORS = ['#10b981', '#eab308', '#a78bfa', '#22d3ee'];

// Each entry: { data, color, filename }
let datasets = [];

// Keep the original reference file so we can resend it to /match
let referenceFile = null;

function filterDefects(data) {
  return {
    ...data,
    anomalies: data.anomalies.filter(a => a.type !== 'cluster'),
  };
}

function mergeDatasets() {
  if (datasets.length === 0) return null;

  const base = datasets[0].data;
  const allAnomalies = [];

  for (const ds of datasets) {
    for (const a of (ds.data.anomalies || [])) {
      allAnomalies.push({ ...a, ringColor: ds.color });
    }
  }

  // Use the longest pipeline across all datasets
  const maxLength = Math.max(
    ...datasets.map(ds => ds.data.project?.pipeline_length_ft || 0)
  );

  return {
    ...base,
    project: { ...base.project, pipeline_length_ft: maxLength || base.project?.pipeline_length_ft },
    anomalies: allAnomalies,
    datasets: datasets.map(ds => ({ color: ds.color, filename: ds.filename })),
  };
}

export async function getPipelineData() {
  const merged = mergeDatasets();
  if (!merged) return null;
  return filterDefects(merged);
}

export async function uploadReference(file) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(CONVERT_URL, { method: 'POST', body: form, headers: NGROK_HEADERS });
  if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
  const json = await res.json();
  referenceFile = file;
  datasets = [{ data: json, color: DATASET_COLORS[0], filename: file.name }];
  return { status: 'success', filename: file.name };
}

export async function uploadComparison(file) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(CONVERT_URL, { method: 'POST', body: form, headers: NGROK_HEADERS });
  if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
  const json = await res.json();
  referenceFile = file;
  datasets = [{ data: json, color: DATASET_COLORS[0], filename: file.name }];
  return { status: 'success', filename: file.name };
}

export async function addDataset(file) {
  if (!referenceFile) throw new Error('No reference file in memory');

  const form = new FormData();
  form.append('run1_file', referenceFile);
  form.append('run2_file', file);

  const res = await fetch(MATCH_URL, { method: 'POST', body: form, headers: NGROK_HEADERS });
  if (!res.ok) throw new Error(`Match failed: ${res.status}`);
  const json = await res.json();

  const colorIdx = datasets.length % DATASET_COLORS.length;
  datasets.push({ data: json, color: DATASET_COLORS[colorIdx], filename: file.name, file });
  return { status: 'success', filename: file.name };
}

// Expose stored files so other pages can send them
export function getReferenceFile() {
  return referenceFile;
}

export function getComparisonFile() {
  return datasets.length > 1 ? datasets[1].file : null;
}

export function getDatasetColors() {
  return datasets.map(ds => ({ color: ds.color, filename: ds.filename }));
}

export async function downloadAligned(datasetId) {
  window.open(`/api/dataset/${datasetId}/download/aligned`);
}

export async function downloadReport(datasetId) {
  window.open(`/api/dataset/${datasetId}/download/report`);
}
