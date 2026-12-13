import type {
  DataQualityList,
  DataQualityOverview,
  DataQualityQuery,
} from '../types/dataQuality';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

async function request(path: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(`${API_BASE}${path}`, {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  const body: unknown = await response.json();
  if (!response.ok) {
    throw new Error(
      typeof body === 'object' && body !== null && 'detail' in body
        ? String((body.detail as { message?: string }).message ?? 'Không thể truy vấn kiểm thử dữ liệu.')
        : 'Không thể truy vấn kiểm thử dữ liệu.',
    );
  }
  return body;
}

export async function readDataQualityOverview(): Promise<DataQualityOverview> {
  return await request('/api/v1/data-quality/overview') as DataQualityOverview;
}

export async function readDataQualityResults(
  query: DataQualityQuery,
  signal?: AbortSignal,
): Promise<DataQualityList> {
  const params = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value !== undefined && value !== '') params.set(key, String(value));
  });
  const suffix = params.size > 0 ? `?${params.toString()}` : '';
  return await request(
    `/api/v1/data-quality/results${suffix}`,
    signal,
  ) as DataQualityList;
}
