import type {
  EtlOverview,
  EtlProcedureList,
  EtlRunDetail,
  EtlRunList,
  EtlRunRequest,
  EtlRunStatus,
  EtlRunValidationResponse,
  EtlValidateResponse,
} from '../types/etl';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

export class EtlApiError extends Error {
  constructor(public readonly code: string, message: string) {
    super(message);
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isString(value: unknown): value is string {
  return typeof value === 'string';
}

async function request(path: string, init: RequestInit = {}): Promise<unknown> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: 'no-store',
    headers: {
      Accept: 'application/json',
      ...(init.headers ?? {}),
    },
  });
  const body: unknown = await response.json();
  if (!response.ok) {
    if (isRecord(body) && isRecord(body.detail)
      && isString(body.detail.code) && isString(body.detail.message)) {
      throw new EtlApiError(body.detail.code, body.detail.message);
    }
    throw new EtlApiError('HTTP_ERROR', 'Không thể kết nối tới máy chủ ETL.');
  }
  return body;
}

async function post(path: string, payload: EtlRunRequest): Promise<unknown> {
  return request(path, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function readEtlOverview(signal?: AbortSignal): Promise<EtlOverview> {
  return await request('/api/v1/etl/overview', { signal }) as EtlOverview;
}

export async function readEtlProcedures(): Promise<EtlProcedureList> {
  return await request('/api/v1/etl/procedures') as EtlProcedureList;
}

export async function validateEtl(payload: EtlRunRequest): Promise<EtlValidateResponse> {
  return await post('/api/v1/etl/validate', payload) as EtlValidateResponse;
}

export async function runEtl(payload: EtlRunRequest): Promise<EtlRunDetail> {
  return await post('/api/v1/etl/runs', payload) as EtlRunDetail;
}

export async function readEtlRuns(
  page: number,
  pageSize: number,
  status?: EtlRunStatus,
  signal?: AbortSignal,
): Promise<EtlRunList> {
  const statusQuery = status ? `&status=${status}` : '';
  return await request(
    `/api/v1/etl/runs?page=${page}&page_size=${pageSize}${statusQuery}`,
    { signal },
  ) as EtlRunList;
}

export async function readEtlRun(
  runId: string,
  signal?: AbortSignal,
): Promise<EtlRunDetail> {
  return await request(`/api/v1/etl/runs/${runId}`, { signal }) as EtlRunDetail;
}

export async function readEtlValidation(
  runId: string,
  signal?: AbortSignal,
): Promise<EtlRunValidationResponse> {
  return await request(
    `/api/v1/etl/runs/${runId}/validation`,
    { signal },
  ) as EtlRunValidationResponse;
}
