export type EtlRunType = 'ALL_DATA' | 'MONTH_RANGE' | 'SINGLE_MONTH';
export type EtlRunStatus = 'PENDING' | 'RUNNING' | 'SUCCESS' | 'FAILED';
export type EtlQualityStatus = 'NOT_CHECKED' | 'PASSED' | 'WARNING' | 'FAILED';
export type EtlCheckStatus = 'PASSED' | 'WARNING' | 'FAILED';

export interface EtlValidationCheck {
  code: string;
  status: EtlCheckStatus;
  message: string;
  target_object?: string | null;
}

export interface EtlValidateResponse {
  valid: boolean;
  checks: EtlValidationCheck[];
  missing_conditions: string[];
}

export interface EtlDatabaseState {
  connected: boolean;
  name: string | null;
  read_only: boolean | null;
}

export interface EtlRunSummary {
  run_id: string;
  actor_id: string;
  run_type: EtlRunType;
  status: EtlRunStatus;
  first_month_end: string;
  last_month_end: string;
  procedure_name: string;
  current_step: string | null;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  error_code: string | null;
  error_message: string | null;
  quality_status: EtlQualityStatus;
  created_at: string;
}

export interface EtlRunDetail extends EtlRunSummary {
  updated_at: string;
}

export interface EtlOverview {
  database: EtlDatabaseState;
  oltp_table_count: number;
  dimension_table_count: number;
  fact_table_count: number;
  procedure_count: number;
  data_from_month: string | null;
  data_to_month: string | null;
  latest_period: string | null;
  default_from_month: string;
  default_to_month: string;
  latest_run: EtlRunSummary | null;
  missing_conditions: string[];
}

export interface EtlProcedure {
  name: string;
  arguments: string;
  exists: boolean;
}

export interface EtlProcedureList {
  procedures: EtlProcedure[];
}

export interface EtlRunList {
  items: EtlRunSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface EtlRunValidationItem {
  run_id: string;
  check_code: string;
  period_end: string;
  target_object: string;
  severity: 'ERROR' | 'WARNING';
  status: EtlCheckStatus;
  expected_value: string | null;
  actual_value: string | null;
  message: string | null;
  checked_at: string;
}

export interface EtlRunValidationResponse {
  run_id: string;
  quality_status: EtlQualityStatus;
  items: EtlRunValidationItem[];
}

export interface EtlRunRequest {
  run_type: EtlRunType;
  from_month?: string;
  to_month?: string;
  month?: string;
}
