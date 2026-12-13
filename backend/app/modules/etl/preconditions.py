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
)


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
                    WHERE table_schema IN ('oltp','datamart')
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
        if missing_tables or missing_procedures:
            checks.append(EtlValidationCheck(
                code="REQUIRED_OBJECTS",
                status="FAILED",
                message="Thiếu bảng hoặc procedure ETL cần thiết.",
                target_object=", ".join(missing_tables + missing_procedures),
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

    def check_input_data(self, last_month_end: date) -> EtlValidationCheck:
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
                          AND d.disbursement_date<=:last_month_end
                          AND (
                            NOT EXISTS (
                              SELECT 1 FROM oltp.debt_classification_history h
                              WHERE h.disbursement_id=d.disbursement_id
                                AND h.classification_date<=:last_month_end
                            )
                            OR NOT EXISTS (
                              SELECT 1 FROM oltp.repayment_schedule s
                              WHERE s.disbursement_id=d.disbursement_id
                                AND s.effective_from<=:last_month_end
                            )
                          )
                    """),
                    {"last_month_end": last_month_end},
                ).scalar_one()
        except SQLAlchemyError:
            return EtlValidationCheck(
                code="INPUT_DATA",
                status="FAILED",
                message="Không thể kiểm tra dữ liệu đầu vào.",
                target_object="oltp.loan_disbursement",
            )
        if int(missing_count) > 0:
            return EtlValidationCheck(
                code="INPUT_DATA",
                status="FAILED",
                message="Có giấy nhận nợ hợp lệ thiếu lịch hoặc phân loại.",
                target_object="oltp.loan_disbursement",
            )
        return EtlValidationCheck(
            code="INPUT_DATA",
            status="PASSED",
            message="Dữ liệu đầu vào cần thiết đã đủ.",
        )

    def validate(
        self,
        first_month_end: date,
        last_month_end: date,
    ) -> tuple[list[EtlValidationCheck], list[str]]:
        checks = [self.check_database()]
        checks.extend(self.check_objects())
        object_ok = all(check.status == "PASSED" for check in checks[1:])
        checks.append(self.check_history())
        if object_ok:
            checks.append(self.check_input_data(last_month_end))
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
