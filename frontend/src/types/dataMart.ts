export type DataMartTableName =
  | 'dim_date'
  | 'dim_customer'
  | 'dim_branch'
  | 'dim_loan_contract'
  | 'dim_loan_disbursement'
  | 'dim_loan_product'
  | 'dim_debt_group'
  | 'fact_contract_monthly'
  | 'fact_disbursement_monthly'
  | 'fact_qtdnd_monthly';

export interface DataMartTable {
  name: DataMartTableName;
  kind: 'DIMENSION' | 'FACT';
  label: string;
  description: string;
  grain: string;
  row_count: number;
  data_from: string | null;
  data_to: string | null;
  loaded_at: string | null;
  columns: string[];
}

export interface DataMartOverview {
  tables: DataMartTable[];
  latest_loaded_at: string | null;
}

export interface DataMartRows {
  table_name: DataMartTableName;
  columns: string[];
  items: Record<string, string | number | boolean | null>[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface DataMartQuery {
  page?: number;
  page_size?: number;
  search?: string;
  period?: string;
  filter_column?: string;
  filter_value?: string;
}
