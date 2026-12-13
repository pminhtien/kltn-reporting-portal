import type {
  BC01FilterOptions,
  BC01Query,
  BC01Response,
  BC02FilterOptions,
  BC02Query,
  BC02Response,
  BC03FilterOptions,
  BC03Query,
  BC03Response,
  BC04FilterOptions,
  BC04Query,
  BC04Response,
  BC05FilterOptions,
  BC05Query,
  BC05Response,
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

function isStringOrNull(value: unknown): value is string | null {
  return value === null || isString(value);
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

function hasPageShape(
  value: Record<string, unknown>,
): value is Record<string, unknown> & {
  items: unknown[];
  totals: Record<string, unknown>;
  period: Record<string, unknown>;
} {
  return typeof value.total === 'number'
    && typeof value.page === 'number'
    && typeof value.page_size === 'number'
    && typeof value.total_pages === 'number'
    && Array.isArray(value.items)
    && isRecord(value.totals)
    && isRecord(value.period);
}

function isBC02FilterOptions(value: unknown): value is BC02FilterOptions {
  if (!isRecord(value) || !Array.isArray(value.branches)
    || !Array.isArray(value.loan_products)
    || !Array.isArray(value.customer_types)
    || !Array.isArray(value.debt_groups)
    || !isRecord(value.period)) return false;
  return value.branches.every(isFilterOption)
    && value.loan_products.every(isFilterOption)
    && value.customer_types.every(isFilterOption)
    && value.debt_groups.every(isFilterOption)
    && isString(value.period.from_month)
    && isString(value.period.to_month);
}

function isBC02Response(value: unknown): value is BC02Response {
  if (!isRecord(value) || !hasPageShape(value)) return false;
  const totals = value.totals;
  if (!isString(totals.ending_balance) || !isString(totals.bad_debt_amount)
    || !isString(totals.overdue_principal_amount)
    || !isStringOrNull(totals.bad_debt_ratio)
    || !isStringOrNull(totals.overdue_ratio)) return false;
  const validItems = value.items.every(item => isRecord(item)
    && typeof item.branch_id === 'number'
    && isString(item.branch_name)
    && typeof item.customer_id === 'number'
    && isString(item.customer_code)
    && isString(item.customer_name)
    && isString(item.customer_type)
    && typeof item.loan_contract_id === 'number'
    && isString(item.contract_no)
    && typeof item.disbursement_id === 'number'
    && isString(item.debt_note_no)
    && typeof item.loan_product_id === 'number'
    && isString(item.product_name)
    && isString(item.ending_balance)
    && typeof item.debt_group_code === 'number'
    && (item.previous_debt_group_code === null || typeof item.previous_debt_group_code === 'number')
    && isString(item.bad_debt_amount)
    && isString(item.overdue_principal_amount)
    && typeof item.dpd === 'number');
  return validItems && isString(value.period.report_month);
}

function isBC03FilterOptions(value: unknown): value is BC03FilterOptions {
  if (!isRecord(value) || !Array.isArray(value.branches)
    || !Array.isArray(value.loan_products) || !isRecord(value.period)) return false;
  return value.branches.every(isFilterOption)
    && value.loan_products.every(isFilterOption)
    && isString(value.period.from_month)
    && isString(value.period.to_month);
}

function isBC03Response(value: unknown): value is BC03Response {
  if (!isRecord(value) || !hasPageShape(value)) return false;
  const totals = value.totals;
  const moneyKeys = [
    'cum_principal_due', 'cum_principal_paid', 'unpaid_principal_due',
    'cum_interest_due', 'cum_interest_paid', 'unpaid_interest_due',
  ];
  if (!moneyKeys.every(key => isString(totals[key]))) return false;
  const validItems = value.items.every(item => isRecord(item)
    && typeof item.branch_id === 'number'
    && isString(item.branch_name)
    && typeof item.customer_id === 'number'
    && isString(item.customer_code)
    && isString(item.customer_name)
    && typeof item.loan_contract_id === 'number'
    && isString(item.contract_no)
    && typeof item.disbursement_id === 'number'
    && isString(item.debt_note_no)
    && typeof item.loan_product_id === 'number'
    && isString(item.product_name)
    && moneyKeys.every(key => isString(item[key]))
    && isString(item.current_maturity_date)
    && typeof item.days_to_maturity === 'number'
    && typeof item.restructure_count === 'number');
  return validItems && isString(value.period.report_month);
}

function isBC04FilterOptions(value: unknown): value is BC04FilterOptions {
  if (!isRecord(value) || !Array.isArray(value.branches)
    || !Array.isArray(value.loan_products)
    || !Array.isArray(value.customer_types)
    || !isRecord(value.period)) return false;
  return value.branches.every(isFilterOption)
    && value.loan_products.every(isFilterOption)
    && value.customer_types.every(isFilterOption)
    && isString(value.period.from_month)
    && isString(value.period.to_month);
}

function isBC04Response(value: unknown): value is BC04Response {
  if (!isRecord(value) || !hasPageShape(value)) return false;
  const totals = value.totals;
  if (!isString(totals.ending_principal_balance)
    || !isString(totals.allocated_collateral_value)
    || !isStringOrNull(totals.coverage_ratio)
    || typeof totals.monthly_monitoring_count !== 'number'
    || !isString(totals.misuse_amount)) return false;
  const validItems = value.items.every(item => isRecord(item)
    && typeof item.branch_id === 'number'
    && isString(item.branch_name)
    && typeof item.customer_id === 'number'
    && isString(item.customer_code)
    && isString(item.customer_name)
    && isString(item.customer_type)
    && typeof item.loan_contract_id === 'number'
    && isString(item.contract_no)
    && typeof item.loan_product_id === 'number'
    && isString(item.product_name)
    && isString(item.ending_principal_balance)
    && isString(item.allocated_collateral_value)
    && isStringOrNull(item.coverage_ratio)
    && typeof item.monthly_monitoring_count === 'number'
    && isStringOrNull(item.last_monitoring_date)
    && typeof item.days_since_last_monitoring === 'number'
    && typeof item.misuse_case_count === 'number'
    && isString(item.misuse_amount));
  return validItems && isString(value.period.report_month);
}

function isBC05FilterOptions(value: unknown): value is BC05FilterOptions {
  if (!isRecord(value) || !Array.isArray(value.branches)
    || !Array.isArray(value.qtdnds)
    || !Array.isArray(value.operating_statuses)
    || !Array.isArray(value.credit_ratings)
    || !Array.isArray(value.compliance_statuses)
    || !isRecord(value.period)) return false;
  return value.branches.every(isFilterOption)
    && value.qtdnds.every(isFilterOption)
    && value.operating_statuses.every(isFilterOption)
    && value.credit_ratings.every(isFilterOption)
    && value.compliance_statuses.every(isFilterOption)
    && isString(value.period.from_month)
    && isString(value.period.to_month);
}

function isBC05Response(value: unknown): value is BC05Response {
  if (!isRecord(value) || !hasPageShape(value)) return false;
  const totals = value.totals;
  if (!isString(totals.coopbank_outstanding)
    || !isStringOrNull(totals.own_total_outstanding)
    || !isStringOrNull(totals.own_overdue_amount)
    || !isStringOrNull(totals.own_bad_debt_amount)
    || !isStringOrNull(totals.own_npl_ratio)) return false;
  const validItems = value.items.every(item => isRecord(item)
    && (item.branch_id === null || typeof item.branch_id === 'number')
    && isStringOrNull(item.branch_name)
    && typeof item.branch_count === 'number'
    && typeof item.customer_id === 'number'
    && isString(item.customer_code)
    && isString(item.customer_name)
    && isStringOrNull(item.qtdnd_code)
    && isString(item.coopbank_outstanding)
    && isStringOrNull(item.own_total_outstanding)
    && isStringOrNull(item.own_overdue_amount)
    && isStringOrNull(item.own_bad_debt_amount)
    && isStringOrNull(item.own_npl_ratio)
    && isStringOrNull(item.capital_adequacy_ratio)
    && isStringOrNull(item.internal_credit_rating)
    && isStringOrNull(item.operating_status)
    && isStringOrNull(item.intervention_status)
    && isStringOrNull(item.reporting_compliance_status)
    && isString(item.actual_observation_date));
  return validItems && isString(value.period.report_month);
}

export async function readBC02FilterOptions(signal: AbortSignal): Promise<BC02FilterOptions> {
  const body = await request('/api/v1/reporting/bc02/filter-options', signal);
  if (!isBC02FilterOptions(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu bộ lọc BC02 không hợp lệ.');
  return body;
}

export async function readBC02Page(query: BC02Query, signal: AbortSignal): Promise<BC02Response> {
  const params = new URLSearchParams({
    report_month: query.report_month,
    page: String(query.page),
    page_size: String(query.page_size),
    sort_by: query.sort_by,
    sort_direction: query.sort_direction,
  });
  if (query.branch_id !== undefined) params.set('branch_id', String(query.branch_id));
  if (query.loan_product_id !== undefined) params.set('loan_product_id', String(query.loan_product_id));
  if (query.customer_type) params.set('customer_type', query.customer_type);
  if (query.debt_group !== undefined) params.set('debt_group', String(query.debt_group));
  if (query.dpd_min !== undefined) params.set('dpd_min', String(query.dpd_min));
  if (query.dpd_max !== undefined) params.set('dpd_max', String(query.dpd_max));
  if (query.search) params.set('search', query.search);
  const body = await request(`/api/v1/reporting/bc02?${params}`, signal);
  if (!isBC02Response(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu BC02 trả về không hợp lệ.');
  return body;
}

export async function readBC03FilterOptions(signal: AbortSignal): Promise<BC03FilterOptions> {
  const body = await request('/api/v1/reporting/bc03/filter-options', signal);
  if (!isBC03FilterOptions(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu bộ lọc BC03 không hợp lệ.');
  return body;
}

export async function readBC03Page(query: BC03Query, signal: AbortSignal): Promise<BC03Response> {
  const params = new URLSearchParams({
    report_month: query.report_month,
    page: String(query.page),
    page_size: String(query.page_size),
    sort_by: query.sort_by,
    sort_direction: query.sort_direction,
  });
  if (query.branch_id !== undefined) params.set('branch_id', String(query.branch_id));
  if (query.loan_product_id !== undefined) params.set('loan_product_id', String(query.loan_product_id));
  if (query.obligation_status) params.set('obligation_status', query.obligation_status);
  if (query.restructure_status) params.set('restructure_status', query.restructure_status);
  if (query.maturity_from) params.set('maturity_from', query.maturity_from);
  if (query.maturity_to) params.set('maturity_to', query.maturity_to);
  if (query.search) params.set('search', query.search);
  const body = await request(`/api/v1/reporting/bc03?${params}`, signal);
  if (!isBC03Response(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu BC03 trả về không hợp lệ.');
  return body;
}

export async function readBC04FilterOptions(signal: AbortSignal): Promise<BC04FilterOptions> {
  const body = await request('/api/v1/reporting/bc04/filter-options', signal);
  if (!isBC04FilterOptions(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu bộ lọc BC04 không hợp lệ.');
  return body;
}

export async function readBC04Page(query: BC04Query, signal: AbortSignal): Promise<BC04Response> {
  const params = new URLSearchParams({
    report_month: query.report_month,
    page: String(query.page),
    page_size: String(query.page_size),
    sort_by: query.sort_by,
    sort_direction: query.sort_direction,
  });
  if (query.branch_id !== undefined) params.set('branch_id', String(query.branch_id));
  if (query.loan_product_id !== undefined) params.set('loan_product_id', String(query.loan_product_id));
  if (query.customer_type) params.set('customer_type', query.customer_type);
  if (query.monitoring_status) params.set('monitoring_status', query.monitoring_status);
  if (query.misuse_status) params.set('misuse_status', query.misuse_status);
  if (query.search) params.set('search', query.search);
  const body = await request(`/api/v1/reporting/bc04?${params}`, signal);
  if (!isBC04Response(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu BC04 trả về không hợp lệ.');
  return body;
}

export async function readBC05FilterOptions(signal: AbortSignal): Promise<BC05FilterOptions> {
  const body = await request('/api/v1/reporting/bc05/filter-options', signal);
  if (!isBC05FilterOptions(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu bộ lọc BC05 không hợp lệ.');
  return body;
}

export async function readBC05Page(query: BC05Query, signal: AbortSignal): Promise<BC05Response> {
  const params = new URLSearchParams({
    report_month: query.report_month,
    page: String(query.page),
    page_size: String(query.page_size),
    sort_by: query.sort_by,
    sort_direction: query.sort_direction,
  });
  if (query.branch_id !== undefined) params.set('branch_id', String(query.branch_id));
  if (query.qtdnd_customer_id !== undefined) params.set('qtdnd_customer_id', String(query.qtdnd_customer_id));
  if (query.operating_status) params.set('operating_status', query.operating_status);
  if (query.credit_rating) params.set('credit_rating', query.credit_rating);
  if (query.compliance_status) params.set('compliance_status', query.compliance_status);
  if (query.search) params.set('search', query.search);
  const body = await request(`/api/v1/reporting/bc05?${params}`, signal);
  if (!isBC05Response(body)) throw new ReportingApiError('HTTP_ERROR', 'Dữ liệu BC05 trả về không hợp lệ.');
  return body;
}
