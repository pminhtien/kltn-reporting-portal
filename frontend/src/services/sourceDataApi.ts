import type {
  Customer,
  SourceDataPage,
} from '../types/sourceData';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

export class SourceDataApiError extends Error {
  constructor(public readonly code: string, message: string) {
    super(message);
  }
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function nullableString(value: unknown): value is string | null {
  return value === null || typeof value === 'string';
}

function customer(value: unknown): value is Customer {
  if (!record(value)) return false;
  return typeof value.customer_id === 'number'
    && typeof value.customer_code === 'string'
    && ['INDIVIDUAL', 'CORPORATE', 'QTDND'].includes(String(value.customer_type))
    && typeof value.customer_name === 'string'
    && nullableString(value.tax_code)
    && nullableString(value.address)
    && nullableString(value.phone_number)
    && nullableString(value.email)
    && typeof value.customer_status === 'string'
    && typeof value.created_date === 'string'
    && (value.affiliated_qtdnd_id === null || typeof value.affiliated_qtdnd_id === 'number')
    && (value.affiliation_type === null || ['MEMBER', 'STAFF'].includes(String(value.affiliation_type)))
    && nullableString(value.total_approved_amount)
    && nullableString(value.coopbank_outstanding_principal)
    && nullableString(value.as_of_date);
}

function customerPage(value: unknown): value is SourceDataPage<Customer> {
  if (!record(value)) return false;
  return Array.isArray(value.items) && value.items.every(customer)
    && typeof value.total === 'number'
    && typeof value.page === 'number'
    && typeof value.page_size === 'number'
    && typeof value.total_pages === 'number';
}

async function request(path: string, signal: AbortSignal): Promise<unknown> {
  const response = await fetch(`${API_BASE}${path}`, {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  const body: unknown = await response.json();
  if (!response.ok) {
    if (record(body) && record(body.detail)
      && typeof body.detail.code === 'string'
      && typeof body.detail.message === 'string') {
      throw new SourceDataApiError(body.detail.code, body.detail.message);
    }
    throw new SourceDataApiError('HTTP_ERROR', 'Không thể kết nối tới máy chủ dữ liệu.');
  }
  return body;
}

export interface CustomerQuery {
  page: number;
  page_size: number;
  search?: string;
  customer_type?: 'INDIVIDUAL' | 'CORPORATE' | 'QTDND';
  customer_status?: string;
}

export async function readCustomers(
  query: CustomerQuery,
  signal: AbortSignal,
): Promise<SourceDataPage<Customer>> {
  const params = new URLSearchParams({
    page: String(query.page),
    page_size: String(query.page_size),
  });
  if (query.search) params.set('search', query.search);
  if (query.customer_type) params.set('customer_type', query.customer_type);
  if (query.customer_status) params.set('customer_status', query.customer_status);

  const body = await request(`/api/v1/source-data/customers?${params}`, signal);
  if (!customerPage(body)) {
    throw new SourceDataApiError('HTTP_ERROR', 'Dữ liệu khách hàng trả về không hợp lệ.');
  }
  return body;
}

export async function readCustomer(
  customerId: number,
  signal: AbortSignal,
): Promise<Customer> {
  const body = await request(`/api/v1/source-data/customers/${customerId}`, signal);
  if (!customer(body)) {
    throw new SourceDataApiError('HTTP_ERROR', 'Dữ liệu khách hàng trả về không hợp lệ.');
  }
  return body;
}

