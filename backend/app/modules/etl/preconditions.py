from calendar import monthrange
from datetime import date

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.modules.etl.errors import (
    EtlAlreadyRunning,
    EtlHistoryMissing,
    EtlObjectsMissing,
    EtlWrongDatabase,
)
from app.modules.etl.quality import periods_between
from app.modules.etl.repository import EtlRunRepository
from app.modules.etl.schemas import EtlRunRequest, EtlValidationCheck


PROCEDURE_SIGNATURES = {
    "load_dimensions": "IN p_from_date date, IN p_to_date date",
    "load_disbursement_month": "IN p_month_end date",
    "load_contract_month": "IN p_month_end date",
    "load_qtdnd_month": "IN p_month_end date",
    "load_all_months": "IN p_first_month_end date, IN p_last_month_end date",
}

REQUIRED_TABLES = (
    "oltp.branch",
    "oltp.customer",
    "oltp.loan_contract",
    "oltp.loan_disbursement",
    "oltp.loan_product",
    "oltp.qtdnd_customer",
    "oltp.qtdnd_operation_snapshot",
    "oltp.loan_transaction",
    "oltp.loan_transaction_allocation",
    "oltp.loan_restructure",
    "oltp.repayment_schedule_detail",
    "oltp.loan_use_of_funds_check",
    "oltp.post_disbursement_monitoring",
    "oltp.loan_collateral",
    "oltp.collateral_valuation_history",
    "oltp.repayment_schedule",
    "oltp.debt_classification_history",
    "datamart.dim_date",
    "datamart.dim_customer",
    "datamart.dim_branch",
    "datamart.dim_loan_contract",
    "datamart.dim_loan_disbursement",
    "datamart.dim_loan_product",
    "datamart.dim_debt_group",
    "datamart.fact_contract_monthly",
    "datamart.fact_disbursement_monthly",
    "datamart.fact_qtdnd_monthly",
    "etl.etl_run",
    "etl.etl_run_validation",
)

REQUIRED_SCHEMA_PRIVILEGES = (
    "oltp",
    "datamart",
    "etl",
)

REQUIRED_TABLE_PRIVILEGES = {
    "oltp.branch": ("SELECT",),
    "oltp.customer": ("SELECT",),
    "oltp.loan_contract": ("SELECT",),
    "oltp.loan_disbursement": ("SELECT",),
    "oltp.loan_product": ("SELECT",),
    "oltp.qtdnd_customer": ("SELECT",),
    "oltp.qtdnd_operation_snapshot": ("SELECT",),
    "oltp.loan_transaction": ("SELECT",),
    "oltp.loan_transaction_allocation": ("SELECT",),
    "oltp.loan_restructure": ("SELECT",),
    "oltp.repayment_schedule_detail": ("SELECT",),
    "oltp.loan_use_of_funds_check": ("SELECT",),
    "oltp.post_disbursement_monitoring": ("SELECT",),
    "oltp.loan_collateral": ("SELECT",),
    "oltp.collateral_valuation_history": ("SELECT",),
    "oltp.repayment_schedule": ("SELECT",),
    "oltp.debt_classification_history": ("SELECT",),
    "datamart.dim_date": ("SELECT", "INSERT", "UPDATE"),
    "datamart.dim_customer": ("SELECT", "INSERT", "UPDATE"),
    "datamart.dim_branch": ("SELECT", "INSERT", "UPDATE"),
    "datamart.dim_loan_contract": ("SELECT", "INSERT", "UPDATE"),
    "datamart.dim_loan_disbursement": ("SELECT", "INSERT", "UPDATE"),
    "datamart.dim_loan_product": ("SELECT", "INSERT", "UPDATE"),
    "datamart.dim_debt_group": ("SELECT", "INSERT", "UPDATE"),
    "datamart.fact_contract_monthly": ("SELECT", "INSERT", "DELETE"),
    "datamart.fact_disbursement_monthly": ("SELECT", "INSERT", "DELETE"),
    "datamart.fact_qtdnd_monthly": ("SELECT", "INSERT", "DELETE"),
    "etl.etl_run": ("SELECT", "INSERT", "UPDATE", "DELETE"),
    "etl.etl_run_validation": ("SELECT", "INSERT", "UPDATE", "DELETE"),
}

REQUIRED_SEQUENCE_PRIVILEGES = {
    "datamart.dim_branch_branch_sk_seq": ("USAGE", "SELECT"),
    "datamart.dim_customer_customer_sk_seq": ("USAGE", "SELECT"),
    "datamart.dim_debt_group_debt_group_sk_seq": ("USAGE", "SELECT"),
    "datamart.dim_loan_contract_contract_sk_seq": ("USAGE", "SELECT"),
    "datamart.dim_loan_disbursement_disbursement_sk_seq": ("USAGE", "SELECT"),
    "datamart.dim_loan_product_product_sk_seq": ("USAGE", "SELECT"),
}


def month_end(value: date) -> date:
    return value.replace(day=monthrange(value.year, value.month)[1])


def normalize_request(
    request: EtlRunRequest,
    settings: Settings,
) -> tuple[date, date]:
    if request.run_type == "ALL_DATA":
        first = month_end(settings.etl_default_from_month)
        last = month_end(settings.etl_default_to_month)
    elif request.run_type == "MONTH_RANGE":
        if request.from_month is None or request.to_month is None:
            raise ValueError("Thiếu tháng bắt đầu hoặc tháng kết thúc.")
        first = month_end(request.from_month)
        last = month_end(request.to_month)
    else:
        if request.month is None:
            raise ValueError("Thiếu tháng nạp lại.")
        first = month_end(request.month)
        last = first
    if first > last:
        raise ValueError("Tháng bắt đầu không được sau tháng kết thúc.")
    return first, last


class EtlPreconditionService:
    def __init__(
        self,
        engine: Engine,
        repository: EtlRunRepository,
    ) -> None:
        self._engine = engine
        self._repository = repository

    def check_database(self) -> EtlValidationCheck:
        with self._engine.begin() as connection:
            database_name = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()
            if database_name != "kltn_sim":
                raise EtlWrongDatabase()
            read_only = connection.execute(
                text("SELECT current_setting('transaction_read_only')")
            ).scalar_one()
        if read_only != "off":
            return EtlValidationCheck(
                code="DATABASE_READ_WRITE",
                status="FAILED",
                message="Phiên ETL không ở chế độ ghi.",
            )
        return EtlValidationCheck(
            code="DATABASE",
            status="PASSED",
            message="Database kltn_sim và chế độ ghi hợp lệ.",
        )

    def check_objects(self) -> list[EtlValidationCheck]:
        checks: list[EtlValidationCheck] = []
        with self._engine.begin() as connection:
            table_rows = connection.execute(
                text("""
                    SELECT table_schema, table_name
                    FROM information_schema.tables
                    WHERE table_schema IN ('oltp','datamart','etl')
                """)
            ).all()
            existing_tables = {
                f"{row[0]}.{row[1]}" for row in table_rows
            }
            missing_tables = sorted(set(REQUIRED_TABLES) - existing_tables)
            procedure_rows = connection.execute(
                text("""
                    SELECT p.proname,
                           pg_get_function_identity_arguments(p.oid) AS arguments
                    FROM pg_proc p
                    JOIN pg_namespace n ON n.oid=p.pronamespace
                    WHERE n.nspname='etl' AND p.prokind='p'
                """)
            ).mappings().all()
            procedure_map = {
                row["proname"]: row["arguments"] for row in procedure_rows
            }
            missing_procedures = sorted(
                name for name in PROCEDURE_SIGNATURES
                if procedure_map.get(name) != PROCEDURE_SIGNATURES[name]
            )
            sequence_rows = connection.execute(
                text("""
                    SELECT sequence_schema, sequence_name
                    FROM information_schema.sequences
                    WHERE sequence_schema='datamart'
                """)
            ).all()
            existing_sequences = {
                f"{row[0]}.{row[1]}" for row in sequence_rows
            }
            missing_sequences = sorted(
                set(REQUIRED_SEQUENCE_PRIVILEGES) - existing_sequences
            )
        if missing_tables or missing_procedures or missing_sequences:
            checks.append(EtlValidationCheck(
                code="REQUIRED_OBJECTS",
                status="FAILED",
                message="Thiếu bảng hoặc procedure ETL cần thiết.",
                target_object=", ".join(
                    missing_tables + missing_procedures + missing_sequences
                ),
            ))
        else:
            checks.append(EtlValidationCheck(
                code="REQUIRED_OBJECTS",
                status="PASSED",
                message="Đã thấy đủ bảng và procedure ETL.",
            ))
        return checks

    def check_history(self) -> EtlValidationCheck:
        if not self._repository.history_tables_exist():
            return EtlValidationCheck(
                code="HISTORY_TABLES",
                status="FAILED",
                message="Chưa có bảng etl.etl_run hoặc etl.etl_run_validation.",
            )
        return EtlValidationCheck(
            code="HISTORY_TABLES",
            status="PASSED",
            message="Đã có bảng nhật ký ETL.",
        )

    def check_concurrency(self) -> EtlValidationCheck:
        lock_key = 726_001
        with self._engine.begin() as connection:
            acquired = connection.execute(
                text("SELECT pg_try_advisory_lock(:lock_key)"),
                {"lock_key": lock_key},
            ).scalar_one()
            if acquired:
                connection.execute(
                    text("SELECT pg_advisory_unlock(:lock_key)"),
                    {"lock_key": lock_key},
                )
        if not acquired:
            raise EtlAlreadyRunning()
        return EtlValidationCheck(
            code="CONCURRENT_RUN",
            status="PASSED",
            message="Không có phiên ETL khác đang chạy.",
        )

    def check_permissions(self) -> EtlValidationCheck:
        schema_values = ", ".join(
            f"('{schema}', 'USAGE')" for schema in REQUIRED_SCHEMA_PRIVILEGES
        )
        table_values = ", ".join(
            f"('{table_name}', '{privilege}')"
            for table_name, privileges in REQUIRED_TABLE_PRIVILEGES.items()
            for privilege in privileges
        )
        sequence_values = ", ".join(
            f"('{sequence_name}', '{privilege}')"
            for sequence_name, privileges in REQUIRED_SEQUENCE_PRIVILEGES.items()
            for privilege in privileges
        )
        procedure_values = ", ".join(
            f"('etl.{name}("
            f"{','.join(arg.rsplit(' ', 1)[-1] for arg in arguments.replace('IN ', '').split(', '))}"
            f")', 'EXECUTE')"
            for name, arguments in PROCEDURE_SIGNATURES.items()
        )
        with self._engine.begin() as connection:
            row = connection.execute(
                text(f"""
                    SELECT
                        (SELECT bool_and(
                            has_schema_privilege(current_user, schema_name, privilege)
                         )
                         FROM (VALUES {schema_values}) required(
                            schema_name, privilege
                         )) AS schema_ok,
                        (SELECT bool_and(
                            has_function_privilege(current_user, function_name, privilege)
                         )
                         FROM (VALUES {procedure_values}) required(
                            function_name, privilege
                         )) AS procedure_ok,
                        (SELECT bool_and(
                            has_table_privilege(current_user, table_name, privilege)
                         )
                         FROM (VALUES {table_values}) required(
                            table_name, privilege
                         )) AS table_ok,
                        (SELECT bool_and(
                            has_sequence_privilege(current_user, sequence_name, privilege)
                         )
                         FROM (VALUES {sequence_values}) required(
                            sequence_name, privilege
                         )) AS sequence_ok
                """)
            ).mappings().one()
        if not all(row[key] is True for key in (
            "schema_ok",
            "procedure_ok",
            "table_ok",
            "sequence_ok",
        )):
            return EtlValidationCheck(
                code="POSTGRESQL_PRIVILEGES",
                status="FAILED",
                message="Role PostgreSQL chưa có đủ quyền ETL tối thiểu.",
                target_object="oltp, datamart, etl",
            )
        return EtlValidationCheck(
            code="POSTGRESQL_PRIVILEGES",
            status="PASSED",
            message="Role PostgreSQL có đủ quyền ETL tối thiểu.",
        )

    def check_input_data(
        self,
        first_month_end: date,
        last_month_end: date,
    ) -> list[EtlValidationCheck]:
        checks: list[EtlValidationCheck] = []
        for period_end in periods_between(first_month_end, last_month_end):
            try:
                with self._engine.begin() as connection:
                    missing_count = connection.execute(
                        text("""
                            SELECT COUNT(*)
                            FROM oltp.loan_disbursement d
                            JOIN oltp.loan_contract c
                              ON c.loan_contract_id=d.loan_contract_id
                            WHERE d.disbursement_status='POSTED'
                              AND c.contract_status='ACTIVE'
                              AND d.disbursement_date<=:period_end
                              AND (
                                NOT EXISTS (
                                  SELECT 1 FROM oltp.debt_classification_history h
                                  WHERE h.disbursement_id=d.disbursement_id
                                    AND h.classification_date<=:period_end
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM oltp.repayment_schedule s
                                  WHERE s.disbursement_id=d.disbursement_id
                                    AND s.effective_from<=:period_end
                                )
                              )
                        """),
                        {"period_end": period_end},
                    ).scalar_one()
            except SQLAlchemyError:
                checks.append(EtlValidationCheck(
                    code="INPUT_DATA",
                    status="FAILED",
                    message=f"Không thể kiểm tra dữ liệu đầu vào kỳ {period_end}.",
                    target_object="oltp.loan_disbursement",
                ))
                continue
            if int(missing_count) > 0:
                checks.append(EtlValidationCheck(
                    code="INPUT_DATA",
                    status="FAILED",
                    message=f"Có giấy nhận nợ hợp lệ thiếu lịch hoặc phân loại kỳ {period_end}.",
                    target_object="oltp.loan_disbursement",
                ))
            else:
                checks.append(EtlValidationCheck(
                    code="INPUT_DATA",
                    status="PASSED",
                    message=f"Dữ liệu đầu vào kỳ {period_end} đã đủ.",
                    target_object="oltp.loan_disbursement",
                ))
        return checks

    def validate(
        self,
        first_month_end: date,
        last_month_end: date,
    ) -> tuple[list[EtlValidationCheck], list[str]]:
        checks = [self.check_database()]
        checks.extend(self.check_objects())
        object_ok = all(check.status == "PASSED" for check in checks[1:])
        checks.append(self.check_history())
        history_ok = checks[-1].status == "PASSED"
        if object_ok and history_ok:
            checks.append(self.check_permissions())
        if object_ok:
            checks.extend(self.check_input_data(first_month_end, last_month_end))
        checks.append(self.check_concurrency())
        missing_conditions = [
            check.code for check in checks if check.status == "FAILED"
        ]
        return checks, missing_conditions

    def require_objects(self) -> None:
        checks = self.check_objects()
        if any(check.status == "FAILED" for check in checks):
            raise EtlObjectsMissing()

    def require_history(self) -> None:
        if self.check_history().status == "FAILED":
            raise EtlHistoryMissing()
