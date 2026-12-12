import type { HealthSnapshot, ReadinessResponse, SchemaHealth } from '../types/health';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
function nullableBoolean(value: unknown): value is boolean | null {
  return value === null || typeof value === 'boolean';
}
function nullableString(value: unknown): value is string | null {
  return value === null || typeof value === 'string';
}
function count(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}
function schema(value: unknown): value is SchemaHealth {
  return record(value) && typeof value.name === 'string' && typeof value.exists === 'boolean'
    && count(value.table_count) && count(value.procedure_count)
    && Array.isArray(value.missing_objects) && value.missing_objects.every(v => typeof v === 'string');
}
function validReadiness(value: unknown): value is ReadinessResponse {
  if (!record(value) || !record(value.database)) return false;
  return (value.status === 'ready' || value.status === 'not_ready')
    && nullableBoolean(value.database.connected) && nullableBoolean(value.database.read_only)
    && nullableString(value.database.name) && nullableString(value.error_code)
    && Array.isArray(value.schemas) && value.schemas.every(schema);
}

async function request(path: string, timeout: number, parent: AbortSignal) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (parent.aborted) abort();
  else parent.addEventListener('abort', abort, { once: true });
  const timer = window.setTimeout(abort, timeout);
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      signal: controller.signal, cache: 'no-store', headers: { Accept: 'application/json' },
    });
    const body: unknown = await response.json();
    return { status: response.status, body };
  } finally {
    window.clearTimeout(timer);
    parent.removeEventListener('abort', abort);
  }
}

export async function readHealth(signal: AbortSignal): Promise<HealthSnapshot> {
  // Nếu API không phản hồi, không suy luận rằng PostgreSQL đã tắt.
  try {
    const { status, body } = await request('/api/v1/health/live', 5000, signal);
    if (status !== 200 || !record(body) || body.status !== 'alive') throw new Error('LIVE_UNAVAILABLE');
  } catch {
    return { live: 'unreachable', ready: null, requestError: 'LIVE_UNAVAILABLE', checkedAt: new Date().toISOString() };
  }

  try {
    const { status, body } = await request('/api/v1/health/ready', 25000, signal);
    // HTTP 503 là phản hồi hợp lệ của readiness, không phải backend bị tắt.
    if (!validReadiness(body) || !([200, 503].includes(status))
        || (status === 200) !== (body.status === 'ready')) throw new Error('READY_UNAVAILABLE');
    return { live: 'alive', ready: body, requestError: null, checkedAt: new Date().toISOString() };
  } catch {
    return { live: 'alive', ready: null, requestError: 'READY_UNAVAILABLE', checkedAt: new Date().toISOString() };
  }
}
