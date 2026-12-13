export type DecimalString = string;
export type ISODate = string;

export type CustomerType = 'INDIVIDUAL' | 'CORPORATE' | 'QTDND';
export type AffiliationType = 'MEMBER' | 'STAFF';
export type ContractStatus = 'ACTIVE' | 'CANCELLED';
export type DisbursementStatus = 'POSTED' | 'CANCELLED';
export type TransactionType = 'REPAYMENT' | 'PREPAYMENT';
export type AllocationType =
  | 'PRINCIPAL'
  | 'NORMAL_INTEREST'
  | 'OVERDUE_INTEREST'
  | 'FEE';
export type InterestRateType = 'NORMAL' | 'OVERDUE';
export type MonitoringType =
  | 'REMOTE_MONITORING'
  | 'USE_OF_FUNDS_CHECK'
  | 'COLLATERAL_CHECK'
  | 'REPAYMENT_CHECK';
export type MonitoringResult = 'NORMAL' | 'VIOLATION_FOUND';
export type SourceDataErrorCode =
  | 'SOURCE_DATA_SERVICE_NOT_IMPLEMENTED'
  | 'NOT_FOUND'
  | 'QUERY_ERROR'
  | 'QUERY_TIMEOUT'
  | 'STATEMENT_TIMEOUT'
  | 'LOCK_TIMEOUT'
  | 'REQUEST_CANCELLED'
  | 'DB_CONNECTION_LOST'
  | 'DB_UNAVAILABLE'
  | 'DB_NOT_CONFIGURED'
  | 'DB_DRIVER_UNAVAILABLE'
  | 'WRONG_DATABASE'
  | 'HTTP_ERROR';

export interface SourceDataErrorDetail {
  code: SourceDataErrorCode;
  message: string;
}

export interface SourceDataErrorEnvelope {
  detail: SourceDataErrorDetail;
}

export interface ValidationErrorItem {
  loc: string[];
  msg: string;
  type: string;
}

export interface ValidationErrorDetail {
  code: 'VALIDATION_ERROR';
  message: string;
  errors: ValidationErrorItem[];
}

export interface ValidationErrorEnvelope {
  detail: ValidationErrorDetail;
}

export interface SourceDataPage<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface FilterOption {
  value: string;
  label: string;
}

export interface Customer {
  customer_id: number;
  customer_code: string;
  customer_type: CustomerType;
  customer_name: string;
  tax_code: string | null;
  address: string | null;
  phone_number: string | null;
  email: string | null;
  customer_status: string;
  created_date: ISODate;
  affiliated_qtdnd_id: number | null;
  affiliation_type: AffiliationType | null;
  total_approved_amount: DecimalString | null;
  coopbank_outstanding_principal: DecimalString | null;
  as_of_date: ISODate | null;
}

export interface Contract {
  loan_contract_id: number;
  contract_no: string;
  customer_id: number;
  branch_id: number;
  loan_product_id: number;
  credit_officer_id: number | null;
  contract_date: ISODate;
  effective_date: ISODate | null;
  approved_amount: DecimalString;
  disbursement_method: string | null;
  repayment_method: string | null;
  contract_status: ContractStatus;
  total_disbursement_amount: DecimalString | null;
  principal_paid: DecimalString | null;
  normal_interest_paid: DecimalString | null;
  overdue_interest_paid: DecimalString | null;
  fee_paid: DecimalString | null;
  remaining_principal: DecimalString | null;
  as_of_date: ISODate | null;
}

export interface InterestRateHistory {
  interest_rate_history_id: number;
  disbursement_id: number;
  rate_type: InterestRateType;
  applied_rate: DecimalString;
  effective_from: ISODate;
  effective_to: ISODate | null;
}

export interface Disbursement {
  disbursement_id: number;
  debt_note_no: string;
  loan_contract_id: number;
  disbursement_date: ISODate;
  disbursement_amount: DecimalString;
  maturity_date: ISODate;
  disbursement_status: DisbursementStatus;
  interest_rates: InterestRateHistory[];
  principal_paid: DecimalString | null;
  normal_interest_paid: DecimalString | null;
  overdue_interest_paid: DecimalString | null;
  fee_paid: DecimalString | null;
  remaining_principal: DecimalString | null;
  normal_interest_rate: DecimalString | null;
  overdue_interest_rate: DecimalString | null;
  as_of_date: ISODate | null;
}

export interface RepaymentScheduleDetail {
  schedule_detail_id: number;
  schedule_id: number;
  installment_no: number;
  due_date: ISODate;
  principal_due: DecimalString;
  interest_due: DecimalString;
  normal_interest_due: DecimalString | null;
  overdue_interest_due: DecimalString | null;
  fee_due: DecimalString;
}

export interface RepaymentSchedule {
  schedule_id: number;
  disbursement_id: number;
  restructure_id: number | null;
  schedule_version: number;
  effective_from: ISODate;
  details: RepaymentScheduleDetail[];
  total_principal_due: DecimalString | null;
  total_normal_interest_due: DecimalString | null;
  total_overdue_interest_due: DecimalString | null;
  total_fee_due: DecimalString | null;
  as_of_date: ISODate | null;
}

export interface LoanTransactionAllocation {
  allocation_id: number;
  loan_transaction_id: number;
  schedule_detail_id: number;
  allocation_type: AllocationType;
  allocated_amount: DecimalString;
}

export interface LoanTransaction {
  loan_transaction_id: number;
  disbursement_id: number;
  transaction_date: ISODate;
  transaction_type: TransactionType;
  allocations: LoanTransactionAllocation[];
}

export interface CollateralValuation {
  valuation_id: number;
  collateral_id: number;
  valuation_date: ISODate;
  valuation_amount: DecimalString;
  valuation_method: string | null;
}

export interface LoanCollateral {
  loan_collateral_id: number;
  loan_contract_id: number;
  collateral_id: number;
  secured_amount: DecimalString;
  effective_date: ISODate;
  release_date: ISODate | null;
}

export interface Collateral {
  collateral_id: number;
  collateral_code: string;
  collateral_type: string;
  collateral_description: string | null;
  owner_customer_id: number | null;
  owner_name: string | null;
  collateral_status: string | null;
  valuations: CollateralValuation[];
  loan_links: LoanCollateral[];
}

export interface UseOfFundsCheck {
  use_of_funds_check_id: number;
  monitoring_id: number;
  disbursement_id: number;
  verified_amount: DecimalString;
  misused_amount: DecimalString;
}

export interface PostDisbursementMonitoring {
  monitoring_id: number;
  loan_contract_id: number;
  monitoring_date: ISODate;
  monitoring_type: MonitoringType;
  monitoring_result: MonitoringResult;
  performed_by: number | null;
  use_of_funds_checks: UseOfFundsCheck[];
}

export interface QTDNDOperation {
  snapshot_id: number;
  qtdnd_customer_id: number;
  as_of_date: ISODate;
  capital_adequacy_ratio: DecimalString | null;
  annual_contribution_amount: DecimalString | null;
  internal_credit_rating: string | null;
  operating_status: string | null;
  intervention_status: string | null;
  reporting_compliance_status: string | null;
  own_total_loans: DecimalString | null;
  own_overdue_debt_amount: DecimalString | null;
  own_bad_debt_amount: DecimalString | null;
  coopbank_outstanding_principal: DecimalString | null;
}

export interface FilterOptionsResponse {
  branches: FilterOption[];
  loan_products: FilterOption[];
  customer_types: FilterOption[];
  customer_statuses: FilterOption[];
  affiliation_types: FilterOption[];
  contract_statuses: FilterOption[];
  disbursement_statuses: FilterOption[];
  transaction_types: FilterOption[];
  monitoring_types: FilterOption[];
  monitoring_results: FilterOption[];
  collateral_types: FilterOption[];
  collateral_statuses: FilterOption[];
  qtdnd_operating_statuses: FilterOption[];
  qtdnd_intervention_statuses: FilterOption[];
  qtdnd_reporting_compliance_statuses: FilterOption[];
}
