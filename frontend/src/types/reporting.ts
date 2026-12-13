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
