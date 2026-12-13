-- DEV-ETL-001 MVP - DDL và GRANT cần người dùng review/chạy thủ công.
-- Không chứa mật khẩu. Sau khi tạo role, DBA phải đặt mật khẩu bằng
-- ALTER ROLE kltn_etl_executor PASSWORD '...'; hoặc cơ chế quản lý secret.

CREATE ROLE kltn_etl_executor LOGIN;
ALTER ROLE kltn_etl_executor
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;

GRANT CONNECT ON DATABASE kltn_sim TO kltn_etl_executor;

REVOKE ALL ON SCHEMA oltp, datamart, etl FROM PUBLIC;
GRANT USAGE ON SCHEMA oltp, datamart, etl TO kltn_etl_executor;

REVOKE EXECUTE ON PROCEDURE
    etl.load_dimensions(date,date),
    etl.load_disbursement_month(date),
    etl.load_contract_month(date),
    etl.load_qtdnd_month(date),
    etl.load_all_months(date,date)
FROM PUBLIC;

GRANT EXECUTE ON PROCEDURE
    etl.load_dimensions(date,date),
    etl.load_disbursement_month(date),
    etl.load_contract_month(date),
    etl.load_qtdnd_month(date),
    etl.load_all_months(date,date)
TO kltn_etl_executor;

-- OLTP: chỉ đọc các bảng mà procedure ETL thực tế truy vấn.
GRANT SELECT ON TABLE
    oltp.branch,
    oltp.customer,
    oltp.qtdnd_customer,
    oltp.loan_product,
    oltp.loan_contract,
    oltp.loan_disbursement,
    oltp.debt_classification_history,
    oltp.repayment_schedule,
    oltp.loan_transaction,
    oltp.loan_transaction_allocation,
    oltp.loan_restructure,
    oltp.repayment_schedule_detail,
    oltp.loan_use_of_funds_check,
    oltp.post_disbursement_monitoring,
    oltp.loan_collateral,
    oltp.collateral_valuation_history,
    oltp.qtdnd_operation_snapshot
TO kltn_etl_executor;

-- Data Mart: dimensions được upsert; facts được xóa/nạp lại theo kỳ.
GRANT SELECT, INSERT, UPDATE ON TABLE
    datamart.dim_date,
    datamart.dim_customer,
    datamart.dim_branch,
    datamart.dim_loan_contract,
    datamart.dim_loan_disbursement,
    datamart.dim_loan_product,
    datamart.dim_debt_group
TO kltn_etl_executor;

GRANT SELECT, INSERT, DELETE ON TABLE
    datamart.fact_contract_monthly,
    datamart.fact_disbursement_monthly,
    datamart.fact_qtdnd_monthly
TO kltn_etl_executor;

GRANT USAGE, SELECT ON SEQUENCE
    datamart.dim_branch_branch_sk_seq,
    datamart.dim_customer_customer_sk_seq,
    datamart.dim_debt_group_debt_group_sk_seq,
    datamart.dim_loan_contract_contract_sk_seq,
    datamart.dim_loan_disbursement_disbursement_sk_seq,
    datamart.dim_loan_product_product_sk_seq
TO kltn_etl_executor;

CREATE TABLE IF NOT EXISTS etl.etl_run (
    run_id uuid PRIMARY KEY,
    actor_id text NOT NULL,
    run_type text NOT NULL
        CHECK (run_type IN ('ALL_DATA', 'MONTH_RANGE', 'SINGLE_MONTH')),
    status text NOT NULL
        CHECK (status IN ('PENDING', 'RUNNING', 'SUCCESS', 'FAILED')),
    first_month_end date NOT NULL,
    last_month_end date NOT NULL,
    procedure_name text NOT NULL DEFAULT 'etl.load_all_months',
    current_step text,
    started_at timestamptz,
    finished_at timestamptz,
    duration_ms bigint
        CHECK (duration_ms IS NULL OR duration_ms >= 0),
    error_code text,
    error_message text,
    quality_status text NOT NULL DEFAULT 'NOT_CHECKED'
        CHECK (quality_status IN ('NOT_CHECKED', 'PASSED', 'WARNING', 'FAILED')),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT etl_run_period_order
        CHECK (first_month_end <= last_month_end),
    CONSTRAINT etl_run_finished_after_started
        CHECK (
            finished_at IS NULL
            OR started_at IS NULL
            OR finished_at >= started_at
        )
);

CREATE INDEX IF NOT EXISTS etl_run_created_at_idx
    ON etl.etl_run (created_at DESC);
CREATE INDEX IF NOT EXISTS etl_run_status_created_at_idx
    ON etl.etl_run (status, created_at DESC);

CREATE TABLE IF NOT EXISTS etl.etl_run_validation (
    run_id uuid NOT NULL
        REFERENCES etl.etl_run(run_id) ON DELETE CASCADE,
    check_code text NOT NULL,
    period_end date NOT NULL,
    target_object text NOT NULL,
    severity text NOT NULL
        CHECK (severity IN ('ERROR', 'WARNING')),
    status text NOT NULL
        CHECK (status IN ('PASSED', 'WARNING', 'FAILED')),
    expected_value text,
    actual_value text,
    message text,
    checked_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_id, check_code, period_end, target_object)
);

CREATE INDEX IF NOT EXISTS etl_run_validation_run_id_idx
    ON etl.etl_run_validation (run_id);

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    etl.etl_run,
    etl.etl_run_validation
TO kltn_etl_executor;

-- Tài khoản chỉ đọc của ứng dụng (DB_USER) cần SELECT trên hai bảng nhật ký.
-- DBA thay tên role thực tế trước khi chạy thủ công; không tự cấp quyền trong
-- quá trình phát triển:
-- GRANT SELECT ON TABLE
--     etl.etl_run,
--     etl.etl_run_validation
-- TO <db_read_only_role>;
