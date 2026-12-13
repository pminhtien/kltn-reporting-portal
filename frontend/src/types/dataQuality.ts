export type DataQualityStatus = 'PASSED' | 'WARNING' | 'FAILED';

export interface DataQualityOverview {
  total: number;
  passed: number;
  warning: number;
  failed: number;
  latest_run_id: string | null;
  latest_quality_status: string | null;
  latest_finished_at: string | null;
  rules: string[];
  tables: string[];
}

export interface DataQualityItem {
  run_id: string;
  check_code: string;
  period_end: string;
  target_object: string;
  severity: 'ERROR' | 'WARNING';
  status: DataQualityStatus;
  expected_value: string | null;
  actual_value: string | null;
  deviation: string | null;
  message: string | null;
  checked_at: string;
}

export interface DataQualityList {
  items: DataQualityItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface DataQualityQuery {
  page?: number;
  page_size?: number;
  period_end?: string;
  table_name?: string;
  rule?: string;
  status?: DataQualityStatus;
}
