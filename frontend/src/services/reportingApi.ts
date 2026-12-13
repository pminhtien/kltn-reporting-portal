import type {
  BC01FilterOptions,
  BC01Query,
  BC01Response,
  FilterOption,
} from '../types/reporting';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

export class ReportingApiError extends Error {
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

function isFilterOption(value: unknown): value is FilterOption {
  return isRecord(value) && isString(value.value) && isString(value.label);
}

function isBC01FilterOptions(value: unknown): value is BC01FilterOptions {
  if (!isRecord(value) || !Array.isArray(value.branches)
    || !Array.isArray(value.loan_products) || !Array.isArray(value.customer_types)
    || !isRecord(value.period)) return false;
  return value.branches.every(isFilterOption)
    && value.loan_products.every(isFilterOption)
    && value.customer_types.every(isFilterOption)
    && isString(value.period.from_month)
    && isString(value.period.to_month);
}

function isBC01Response(value: unknown): value is BC01Response {
  if (!isRecord(value) || !Array.isArray(value.items)
    || !isRecord(value.totals) || !isRecord(value.period)) return false;
  const totals = value.totals;
  const moneyKeys = [
    'opening_balance',
    'disbursement_amount',
    'principal_collected',
    'ending_balance',
    'balance_change',
  ];
  const validTotals = moneyKeys.every(key => isString(totals[key]));
  const validItems = value.items.every(item => {
    if (!isRecord(item)) return false;
    return typeof item.branch_id === 'number'
      && isString(item.branch_name)
      && typeof item.customer_id === 'number'
      && isString(item.customer_code)
      && isString(item.customer_name)
      && ['INDIVIDUAL', 'CORPORATE', 'QTDND'].includes(String(item.customer_type))
      && typeof item.loan_contract_id === 'number'
      && isString(item.contract_no)
      && typeof item.disbursement_id === 'number'
      && isString(item.debt_note_no)
      && typeof item.loan_product_id === 'number'
      && isString(item.product_name)
      && moneyKeys.every(key => isString(item[key]));
  });
  return validItems
    && validTotals
    && typeof value.total === 'number'
    && typeof value.page === 'number'
    && typeof value.page_size === 'number'
    && typeof value.total_pages === 'number'
    && isString(value.period.from_month)
    && isString(value.period.to_month);
}

async function request(path: string, signal: AbortSignal): Promise<unknown> {
  const response = await fetch(`${API_BASE}${path}`, {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  const body: unknown = await response.json();
  if (!response.ok) {
    if (isRecord(body) && isRecord(body.detail)
      && isString(body.detail.code) && isString(body.detail.message)) {
      throw new ReportingApiError(body.detail.code, body.detail.message);
    }
    throw new ReportingApiError('HTTP_ERROR', 'Không thể kết nối tới máy chủ dữ liệu.');
  }
  return body;
}

export async function readBC01FilterOptions(
  signal: AbortSignal,
): Promise<BC01FilterOptions> {
  const body = await request('/api/v1/reporting/bc01/filter-options', signal);
  if (!isBC01FilterOptions(body)) {
    throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu bộ lọc báo cáo không hợp lệ.');
  }
  return body;
}

export async function readBC01Page(
  query: BC01Query,
  signal: AbortSignal,
): Promise<BC01Response> {
  const params = new URLSearchParams({
    from_month: query.from_month,
    to_month: query.to_month,
    page: String(query.page),
    page_size: String(query.page_size),
    sort_by: query.sort_by,
    sort_direction: query.sort_direction,
  });
  if (query.branch_id !== undefined) params.set('branch_id', String(query.branch_id));
  if (query.loan_product_id !== undefined) {
    params.set('loan_product_id', String(query.loan_product_id));
  }
  if (query.customer_type) params.set('customer_type', query.customer_type);
  if (query.search) params.set('search', query.search);

  const body = await request(`/api/v1/reporting/bc01?${params}`, signal);
  if (!isBC01Response(body)) {
    throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu BC01 trả về không hợp lệ.');
  }
  return body;
}
