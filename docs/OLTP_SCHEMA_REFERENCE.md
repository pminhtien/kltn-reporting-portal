# Tham chiếu 24 bảng OLTP

Trích lược tự động từ kltn_sim_schema.sql bản 12/12/2026. Chỉ metadata cấu trúc, không có dữ liệu, không phải migration. `?` = nullable, nếu không có ? thì NOT NULL. Kiểm tra DDL gốc cục bộ khi cần FK/UNIQUE/constraint đầy đủ.

| Bảng | Cột : kiểu |
|---|---|
| `branch` | branch_id: integer, branch_code: varchar(40), branch_name: varchar(255), branch_type: varchar(50)?, parent_branch_id: integer? |
| `collateral` | collateral_id: integer, collateral_code: varchar(60), collateral_type: varchar(60), collateral_description: text?, owner_customer_id: integer?, owner_name: varchar(255)?, collateral_status: varchar(30)? |
| `collateral_valuation_history` | valuation_id: integer, collateral_id: integer, valuation_date: date, valuation_amount: numeric(18,0), valuation_method: varchar(100)? |
| `corporate_customer` | customer_id: integer, enterprise_registration_no: varchar(60)?, incorporation_date: date?, business_sector: varchar(100)?, charter_capital: numeric(18,0)?, legal_representative_name: varchar(255)?, legal_representative_title: varchar(100)? |
| `customer` | customer_id: integer, customer_code: varchar(40), customer_type: varchar(20), customer_name: varchar(255), tax_code: varchar(30)?, address: text?, phone_number: varchar(40)?, email: varchar(255)?, customer_status: varchar(30), created_date: date, affiliated_qtdnd_id: integer?, affiliation_type: varchar(10)? |
| `debt_classification_history` | classification_id: integer, disbursement_id: integer, classification_date: date, debt_group: smallint, classification_basis: varchar(20)? |
| `employee` | employee_id: integer, employee_code: varchar(40), full_name: varchar(255), position_title: varchar(100)?, branch_id: integer, employee_status: varchar(30)? |
| `individual_customer` | customer_id: integer, date_of_birth: date?, identity_document_type: varchar(40)?, identity_document_no: varchar(60)?, identity_issue_date: date? |
| `interest_rate_history` | interest_rate_history_id: integer, disbursement_id: integer, rate_type: varchar(20), applied_rate: numeric(9,4), effective_from: date, effective_to: date? |
| `loan_collateral` | loan_collateral_id: integer, loan_contract_id: integer, collateral_id: integer, secured_amount: numeric(18,0), effective_date: date, release_date: date? |
| `loan_contract` | loan_contract_id: integer, contract_no: varchar(60), customer_id: integer, branch_id: integer, loan_product_id: integer, credit_officer_id: integer?, contract_date: date, effective_date: date?, approved_amount: numeric(18,0), disbursement_method: varchar(60)?, repayment_method: varchar(60)?, contract_status: varchar(20) |
| `loan_contract_funding_source` | loan_contract_funding_source_id: integer, loan_contract_id: integer, funding_source_id: integer, participant_customer_id: integer?, allocated_amount: numeric(18,0) |
| `loan_disbursement` | disbursement_id: integer, debt_note_no: varchar(60), loan_contract_id: integer, disbursement_date: date, disbursement_amount: numeric(18,0), maturity_date: date, disbursement_status: varchar(20) |
| `loan_funding_source` | funding_source_id: integer, funding_source_code: varchar(40), funding_source_name: varchar(255), funding_source_type: varchar(30) |
| `loan_product` | loan_product_id: integer, product_code: varchar(40), product_name: varchar(255), borrower_group: varchar(20), loan_method: varchar(60)?, interest_rate_type: varchar(50)?, repayment_method: varchar(60)?, collateral_required_flag: boolean?, product_status: varchar(30)? |
| `loan_restructure` | restructure_id: integer, disbursement_id: integer, restructure_type: varchar(20), effective_date: date, new_maturity_date: date |
| `loan_transaction` | loan_transaction_id: integer, disbursement_id: integer, transaction_date: date, transaction_type: varchar(20) |
| `loan_transaction_allocation` | allocation_id: integer, loan_transaction_id: integer, schedule_detail_id: integer, allocation_type: varchar(20), allocated_amount: numeric(18,0) |
| `loan_use_of_funds_check` | use_of_funds_check_id: integer, monitoring_id: integer, disbursement_id: integer, verified_amount: numeric(18,0), misused_amount: numeric(18,0) |
| `post_disbursement_monitoring` | monitoring_id: integer, loan_contract_id: integer, monitoring_date: date, monitoring_type: varchar(30), monitoring_result: varchar(30), performed_by: integer? |
| `qtdnd_customer` | customer_id: integer, qtdnd_code: varchar(40), membership_status: varchar(50)?, membership_start_date: date? |
| `qtdnd_operation_snapshot` | snapshot_id: integer, qtdnd_customer_id: integer, as_of_date: date, capital_adequacy_ratio: numeric(6,2)?, annual_contribution_amount: numeric(18,0)?, internal_credit_rating: varchar(20)?, operating_status: varchar(50)?, intervention_status: varchar(50)?, reporting_compliance_status: varchar(50)?, own_total_loans: numeric(18,0)?, own_overdue_debt_amount: numeric(18,0)?, own_bad_debt_amount: numeric(18,0)? |
| `repayment_schedule` | schedule_id: integer, disbursement_id: integer, restructure_id: integer?, schedule_version: integer, effective_from: date |
| `repayment_schedule_detail` | schedule_detail_id: integer, schedule_id: integer, installment_no: integer, due_date: date, principal_due: numeric(18,0), interest_due: numeric(18,0), fee_due: numeric(18,0) |

## CHECK giới hạn tập giá trị
- `customer.affiliation_type`: MEMBER, STAFF.
- `customer.customer_type`: INDIVIDUAL, CORPORATE, QTDND.
- `debt_classification_history.classification_basis`: DPD, RESTRUCTURE, QUALITATIVE.
- `interest_rate_history.rate_type`: NORMAL, OVERDUE.
- `loan_contract.contract_status`: ACTIVE, CANCELLED.
- `loan_disbursement.disbursement_status`: POSTED, CANCELLED.
- `loan_funding_source.funding_source_type`: OWN_CAPITAL, EQUALIZATION, NHHTX_PARTICIPATION, QTDND_PARTICIPATION, PROJECT_FUNDING.
- `loan_product.borrower_group`: CORPORATE, INDIVIDUAL, QTDND, QTDND_MEMBER.
- `loan_restructure.restructure_type`: EXTENSION, TERM_ADJUSTMENT.
- `loan_transaction.transaction_type`: REPAYMENT, PREPAYMENT.
- `loan_transaction_allocation.allocation_type`: PRINCIPAL, NORMAL_INTEREST, OVERDUE_INTEREST, FEE.
- `post_disbursement_monitoring.monitoring_result`: NORMAL, VIOLATION_FOUND.
- `post_disbursement_monitoring.monitoring_type`: REMOTE_MONITORING, USE_OF_FUNDS_CHECK, COLLATERAL_CHECK, REPAYMENT_CHECK.

Nhóm nợ 1–5. Các cột trạng thái khác không có CHECK enum: dùng str, nullable đúng cột, lấy lựa chọn lọc từ nguồn thực tế; không bịa Literal. QTDND operating_status không phải enum đóng. Không đổi NULL thành 0. Khi JOIN ngoài, trường kết quả có thể nullable dù cột nguồn NOT NULL.
