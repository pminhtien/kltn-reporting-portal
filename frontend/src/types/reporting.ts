export type DecimalString = string;
export type ISODate = string;

export type BC01CustomerType = 'INDIVIDUAL' | 'CORPORATE' | 'QTDND';
export type BC01SortBy =
  | 'customer_code'
  | 'customer_name'
  | 'contract_no'
  | 'debt_note_no'
  | 'branch_name'
  | 'product_name'
  | 'opening_balance'
  | 'disbursement_amount'
  | 'principal_collected'
  | 'ending_balance'
  | 'balance_change';
export type BC01SortDirection = 'asc' | 'desc';

export interface FilterOption {
  value: string;
  label: string;
}

export interface BC01AvailablePeriod {
  from_month: ISODate;
  to_month: ISODate;
}

export interface BC01FilterOptions {
  branches: FilterOption[];
  loan_products: FilterOption[];
  customer_types: FilterOption[];
  period: BC01AvailablePeriod;
}

export interface BC01Item {
  branch_id: number;
  branch_name: string;
  customer_id: number;
  customer_code: string;
  customer_name: string;
  customer_type: BC01CustomerType;
  loan_contract_id: number;
  contract_no: string;
  disbursement_id: number;
  debt_note_no: string;
  loan_product_id: number;
  product_name: string;
  opening_balance: DecimalString;
  disbursement_amount: DecimalString;
  principal_collected: DecimalString;
  ending_balance: DecimalString;
  balance_change: DecimalString;
}

export interface BC01Totals {
  opening_balance: DecimalString;
  disbursement_amount: DecimalString;
  principal_collected: DecimalString;
  ending_balance: DecimalString;
  balance_change: DecimalString;
}

export interface BC01Period {
  from_month: ISODate;
  to_month: ISODate;
}

export interface BC01Response {
  items: BC01Item[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  totals: BC01Totals;
  period: BC01Period;
}

export interface BC01Query {
  from_month: ISODate;
  to_month: ISODate;
  branch_id?: number;
  loan_product_id?: number;
  customer_type?: BC01CustomerType;
  search?: string;
  page: number;
  page_size: number;
  sort_by: BC01SortBy;
  sort_direction: BC01SortDirection;
}

export type BC02SortBy =
  | 'customer_code' | 'customer_name' | 'contract_no' | 'debt_note_no'
  | 'branch_name' | 'product_name' | 'ending_balance' | 'debt_group_code'
  | 'bad_debt_amount' | 'overdue_principal_amount' | 'dpd';
export type BC02SortDirection = 'asc' | 'desc';

export interface BC02FilterOptions {
  branches: FilterOption[];
  loan_products: FilterOption[];
  customer_types: FilterOption[];
  debt_groups: FilterOption[];
  period: BC01AvailablePeriod;
}

export interface BC02Item {
  branch_id: number;
  branch_name: string;
  customer_id: number;
  customer_code: string;
  customer_name: string;
  customer_type: BC01CustomerType;
  loan_contract_id: number;
  contract_no: string;
  disbursement_id: number;
  debt_note_no: string;
  loan_product_id: number;
  product_name: string;
  ending_balance: DecimalString;
  debt_group_code: number;
  previous_debt_group_code: number | null;
  bad_debt_amount: DecimalString;
  overdue_principal_amount: DecimalString;
  dpd: number;
}

export interface BC02Totals {
  ending_balance: DecimalString;
  bad_debt_amount: DecimalString;
  overdue_principal_amount: DecimalString;
  bad_debt_ratio: DecimalString | null;
  overdue_ratio: DecimalString | null;
}

export interface BC02Response {
  items: BC02Item[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  totals: BC02Totals;
  period: { report_month: ISODate };
}

export interface BC02Query {
  report_month: ISODate;
  branch_id?: number;
  loan_product_id?: number;
  customer_type?: BC01CustomerType;
  debt_group?: number;
  dpd_min?: number;
  dpd_max?: number;
  search?: string;
  page: number;
  page_size: number;
  sort_by: BC02SortBy;
  sort_direction: BC02SortDirection;
}

export type BC03SortBy =
  | 'customer_code' | 'customer_name' | 'contract_no' | 'debt_note_no'
  | 'branch_name' | 'product_name' | 'cum_principal_due'
  | 'cum_principal_paid' | 'unpaid_principal_due' | 'cum_interest_due'
  | 'cum_interest_paid' | 'unpaid_interest_due' | 'current_maturity_date'
  | 'days_to_maturity' | 'restructure_count';
export type BC03SortDirection = 'asc' | 'desc';
export type BC03ObligationStatus = 'NO_UNPAID' | 'HAS_UNPAID' | 'OVERDUE';
export type BC03RestructureStatus = 'RESTRUCTURED' | 'NOT_RESTRUCTURED';

export interface BC03FilterOptions {
  branches: FilterOption[];
  loan_products: FilterOption[];
  period: BC01AvailablePeriod;
}

export interface BC03Item {
  branch_id: number;
  branch_name: string;
  customer_id: number;
  customer_code: string;
  customer_name: string;
  loan_contract_id: number;
  contract_no: string;
  disbursement_id: number;
  debt_note_no: string;
  loan_product_id: number;
  product_name: string;
  cum_principal_due: DecimalString;
  cum_principal_paid: DecimalString;
  unpaid_principal_due: DecimalString;
  cum_interest_due: DecimalString;
  cum_interest_paid: DecimalString;
  unpaid_interest_due: DecimalString;
  current_maturity_date: ISODate;
  days_to_maturity: number;
  restructure_count: number;
}

export interface BC03Totals {
  cum_principal_due: DecimalString;
  cum_principal_paid: DecimalString;
  unpaid_principal_due: DecimalString;
  cum_interest_due: DecimalString;
  cum_interest_paid: DecimalString;
  unpaid_interest_due: DecimalString;
}

export interface BC03Response {
  items: BC03Item[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  totals: BC03Totals;
  period: { report_month: ISODate };
}

export interface BC03Query {
  report_month: ISODate;
  branch_id?: number;
  loan_product_id?: number;
  obligation_status?: BC03ObligationStatus;
  restructure_status?: BC03RestructureStatus;
  maturity_from?: ISODate;
  maturity_to?: ISODate;
  search?: string;
  page: number;
  page_size: number;
  sort_by: BC03SortBy;
  sort_direction: BC03SortDirection;
}

export type BC04SortBy =
  | 'customer_code' | 'customer_name' | 'contract_no' | 'branch_name'
  | 'product_name' | 'ending_principal_balance'
  | 'allocated_collateral_value' | 'coverage_ratio'
  | 'monthly_monitoring_count' | 'last_monitoring_date'
  | 'days_since_last_monitoring' | 'misuse_case_count' | 'misuse_amount';
export type BC04SortDirection = 'asc' | 'desc';
export type BC04MonitoringStatus = 'HAS_MONITORING' | 'NO_MONITORING';
export type BC04MisuseStatus = 'VIOLATION_FOUND' | 'NORMAL';

export interface BC04FilterOptions {
  branches: FilterOption[];
  loan_products: FilterOption[];
  customer_types: FilterOption[];
  period: BC01AvailablePeriod;
}

export interface BC04Item {
  branch_id: number;
  branch_name: string;
  customer_id: number;
  customer_code: string;
  customer_name: string;
  customer_type: BC01CustomerType;
  loan_contract_id: number;
  contract_no: string;
  loan_product_id: number;
  product_name: string;
  ending_principal_balance: DecimalString;
  allocated_collateral_value: DecimalString;
  coverage_ratio: DecimalString | null;
  monthly_monitoring_count: number;
  last_monitoring_date: ISODate | null;
  days_since_last_monitoring: number;
  misuse_case_count: number;
  misuse_amount: DecimalString;
}

export interface BC04Totals {
  ending_principal_balance: DecimalString;
  allocated_collateral_value: DecimalString;
  coverage_ratio: DecimalString | null;
  monthly_monitoring_count: number;
  misuse_amount: DecimalString;
}

export interface BC04Response {
  items: BC04Item[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  totals: BC04Totals;
  period: { report_month: ISODate };
}

export interface BC04Query {
  report_month: ISODate;
  branch_id?: number;
  loan_product_id?: number;
  customer_type?: BC01CustomerType;
  monitoring_status?: BC04MonitoringStatus;
  misuse_status?: BC04MisuseStatus;
  search?: string;
  page: number;
  page_size: number;
  sort_by: BC04SortBy;
  sort_direction: BC04SortDirection;
}

export type BC05SortBy =
  | 'customer_code' | 'customer_name' | 'qtdnd_code' | 'branch_name'
  | 'coopbank_outstanding' | 'own_total_outstanding'
  | 'own_overdue_amount' | 'own_bad_debt_amount' | 'own_npl_ratio'
  | 'capital_adequacy_ratio' | 'internal_credit_rating'
  | 'actual_observation_date';
export type BC05SortDirection = 'asc' | 'desc';

export interface BC05FilterOptions {
  branches: FilterOption[];
  qtdnds: FilterOption[];
  operating_statuses: FilterOption[];
  credit_ratings: FilterOption[];
  compliance_statuses: FilterOption[];
  period: BC01AvailablePeriod;
}

export interface BC05Item {
  branch_id: number | null;
  branch_name: string | null;
  branch_count: number;
  customer_id: number;
  customer_code: string;
  customer_name: string;
  qtdnd_code: string | null;
  coopbank_outstanding: DecimalString;
  own_total_outstanding: DecimalString | null;
  own_overdue_amount: DecimalString | null;
  own_bad_debt_amount: DecimalString | null;
  own_npl_ratio: DecimalString | null;
  capital_adequacy_ratio: DecimalString | null;
  internal_credit_rating: string | null;
  operating_status: string | null;
  intervention_status: string | null;
  reporting_compliance_status: string | null;
  actual_observation_date: ISODate;
}

export interface BC05Totals {
  coopbank_outstanding: DecimalString;
  own_total_outstanding: DecimalString | null;
  own_overdue_amount: DecimalString | null;
  own_bad_debt_amount: DecimalString | null;
  own_npl_ratio: DecimalString | null;
}

export interface BC05Response {
  items: BC05Item[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  totals: BC05Totals;
  period: { report_month: ISODate };
}

export interface BC05Query {
  report_month: ISODate;
  branch_id?: number;
  qtdnd_customer_id?: number;
  operating_status?: string;
  credit_rating?: string;
  compliance_status?: string;
  search?: string;
  page: number;
  page_size: number;
  sort_by: BC05SortBy;
  sort_direction: BC05SortDirection;
}
