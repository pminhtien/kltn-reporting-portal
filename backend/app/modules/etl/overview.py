from datetime import date

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.modules.etl.preconditions import PROCEDURE_SIGNATURES
from app.modules.etl.preconditions import EtlPreconditionService
from app.modules.etl.repository import EtlRunRepository
from app.modules.etl.schemas import (
    EtlDatabaseState,
    EtlOverview,
    EtlProcedure,
    EtlProcedureList,
    EtlRunSummary,
)


class EtlOverviewService:
    def __init__(
        self,
        engine: Engine,
        repository: EtlRunRepository,
        settings: Settings,
    ) -> None:
        self._engine = engine
        self._repository = repository
        self._settings = settings

    def get(self) -> EtlOverview:
        missing_conditions: list[str] = []
        database_name: str | None = None
        read_only: str | None = None
        table_counts: dict[str, int] = {
            "oltp_table_count": 0,
            "dimension_table_count": 0,
            "fact_table_count": 0,
        }
        procedure_count = 0
        data_range: dict[str, date | None] = {
            "data_from_month": None,
            "data_to_month": None,
        }
        latest_period: date | None = None
        try:
            with self._engine.begin() as connection:
                database_name = connection.execute(
                    text("SELECT current_database()")
                ).scalar_one()
                read_only = connection.execute(
                    text("SELECT current_setting('transaction_read_only')")
                ).scalar_one()
                # Catalog counts include tables outside the ETL SELECT allow-list.
                table_counts = connection.execute(
                    text("""
                        SELECT
                          (SELECT COUNT(*) FROM pg_catalog.pg_class c
                           JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                           WHERE n.nspname='oltp' AND c.relkind IN ('r','p'))
                            AS oltp_table_count,
                          (SELECT COUNT(*) FROM pg_catalog.pg_class c
                           JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                           WHERE n.nspname='datamart' AND c.relkind IN ('r','p')
                             AND starts_with(c.relname, 'dim_'))
                            AS dimension_table_count,
                          (SELECT COUNT(*) FROM pg_catalog.pg_class c
                           JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                           WHERE n.nspname='datamart' AND c.relkind IN ('r','p')
                             AND starts_with(c.relname, 'fact_'))
                            AS fact_table_count
                    """)
                ).mappings().one()
                procedure_count = connection.execute(
                    text("""
                        SELECT COUNT(*) FROM pg_proc p
                        JOIN pg_namespace n ON n.oid=p.pronamespace
                        WHERE n.nspname='etl' AND p.prokind='p'
                    """)
                ).scalar_one()
                data_range = connection.execute(
                    text("""
                        SELECT MIN(disbursement_date) AS data_from_month,
                               MAX(disbursement_date) AS data_to_month
                        FROM oltp.loan_disbursement
                    """)
                ).mappings().one()
                latest_period = connection.execute(
                    text("""
                        SELECT MAX(d.calendar_date)
                        FROM datamart.dim_date d
                        JOIN datamart.fact_disbursement_monthly f
                          ON f.date_sk=d.date_sk
                        WHERE d.is_month_end
                    """)
                ).scalar_one_or_none()
        except SQLAlchemyError:
            missing_conditions.append("ETL_METADATA_UNAVAILABLE")
        if database_name != "kltn_sim":
            missing_conditions.append("WRONG_DATABASE")
        if read_only != "off":
            missing_conditions.append("DATABASE_READ_ONLY")
        try:
            history_exists = self._repository.history_tables_exist()
        except SQLAlchemyError:
            history_exists = False
            missing_conditions.append("ETL_HISTORY_MISSING")
        if not history_exists:
            missing_conditions.append("ETL_HISTORY_MISSING")
        try:
            latest_run = self._repository.latest_run() if history_exists else None
        except SQLAlchemyError:
            latest_run = None
            missing_conditions.append("ETL_HISTORY_UNAVAILABLE")
        try:
            object_checks = EtlPreconditionService(
                self._engine,
                self._repository,
            ).check_objects()
        except SQLAlchemyError:
            object_checks = []
            missing_conditions.append("ETL_OBJECTS_UNAVAILABLE")
        if any(check.status == "FAILED" for check in object_checks):
            missing_conditions.append("ETL_OBJECTS_MISSING")
        return EtlOverview(
            database=EtlDatabaseState(
                connected=database_name is not None,
                name=database_name,
                read_only=read_only == "on" if read_only is not None else None,
            ),
            oltp_table_count=int(table_counts["oltp_table_count"]),
            dimension_table_count=int(table_counts["dimension_table_count"]),
            fact_table_count=int(table_counts["fact_table_count"]),
            procedure_count=int(procedure_count),
            data_from_month=data_range["data_from_month"],
            data_to_month=data_range["data_to_month"],
            latest_period=latest_period,
            default_from_month=self._settings.etl_default_from_month,
            default_to_month=self._settings.etl_default_to_month,
            latest_run=EtlRunSummary.model_validate(latest_run)
            if latest_run is not None else None,
            missing_conditions=missing_conditions,
        )

    def procedures(self) -> EtlProcedureList:
        with self._engine.begin() as connection:
            rows = connection.execute(
                text("""
                    SELECT p.proname,
                           pg_get_function_identity_arguments(p.oid) AS arguments
                    FROM pg_proc p
                    JOIN pg_namespace n ON n.oid=p.pronamespace
                    WHERE n.nspname='etl' AND p.prokind='p'
                """)
            ).mappings().all()
        procedure_map = {row["proname"]: row["arguments"] for row in rows}
        procedures = [
            EtlProcedure(
                name=name,
                arguments=PROCEDURE_SIGNATURES[name],
                exists=procedure_map.get(name) == PROCEDURE_SIGNATURES[name],
            )
            for name in PROCEDURE_SIGNATURES
        ]
        return EtlProcedureList(procedures=procedures)
