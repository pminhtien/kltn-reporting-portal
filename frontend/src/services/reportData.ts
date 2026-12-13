export type ReportKey = 'BC01' | 'BC02' | 'BC03' | 'BC04' | 'BC05';

export interface ReportDataset {
  labels: string[];
  values: number[];
  unit?: string;
}

export interface LocalReportData {
  reports: Partial<Record<ReportKey, ReportDataset>>;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function parseDataset(value: unknown): ReportDataset | null {
  if (!isRecord(value) || !Array.isArray(value.labels) || !Array.isArray(value.values)) {
    return null;
  }
  if (!value.labels.every(label => typeof label === 'string')
    || !value.values.every(item => typeof item === 'number' && Number.isFinite(item))) {
    return null;
  }
  if (value.labels.length !== value.values.length) return null;
  return {
    labels: value.labels,
    values: value.values,
    unit: typeof value.unit === 'string' ? value.unit : undefined,
  };
}

function parseJson(value: unknown): LocalReportData | null {
  if (!isRecord(value) || !isRecord(value.reports)) return null;
  const reports: Partial<Record<ReportKey, ReportDataset>> = {};
  for (const key of ['BC01', 'BC02', 'BC03', 'BC04', 'BC05'] as const) {
    const dataset = parseDataset(value.reports[key]);
    if (dataset) reports[key] = dataset;
  }
  return { reports };
}

function parseCsv(text: string): LocalReportData | null {
  const rows = text.trim().split(/\r?\n/).map(row => row.split(','));
  if (rows.length < 2) return null;
  const reports: Partial<Record<ReportKey, ReportDataset>> = {};
  for (const row of rows.slice(1)) {
    const [key, label, rawValue, unit] = row;
    if (!key || !label || !rawValue) continue;
    if (!['BC01', 'BC02', 'BC03', 'BC04', 'BC05'].includes(key)) continue;
    const value = Number(rawValue);
    if (!Number.isFinite(value)) continue;
    const reportKey = key as ReportKey;
    const current = reports[reportKey] ?? { labels: [], values: [], unit: unit || undefined };
    current.labels.push(label);
    current.values.push(value);
    reports[reportKey] = current;
  }
  return { reports };
}

export async function readLocalReportData(signal: AbortSignal): Promise<LocalReportData> {
  let jsonData: LocalReportData | null = null;
  const jsonResponse = await fetch('/demo-data/report-data.json', {
    signal,
    cache: 'no-store',
  });
  if (jsonResponse.ok) {
    jsonData = parseJson(await jsonResponse.json());
    if (jsonData && Object.keys(jsonData.reports).length) return jsonData;
  }

  const csvResponse = await fetch('/demo-data/report-data.csv', {
    signal,
    cache: 'no-store',
  });
  if (csvResponse.ok) {
    const parsed = parseCsv(await csvResponse.text());
    if (parsed) return parsed;
  }
  if (jsonData) return jsonData;
  throw new Error('LOCAL_DATA_NOT_CONFIGURED');
}
