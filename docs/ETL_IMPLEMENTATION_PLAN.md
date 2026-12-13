# Kế hoạch triển khai DEV-ETL-001 — ETL-01

Trạng thái MVP: đã triển khai backend/frontend demo, chưa chạy ETL thật,
chưa chạy DDL/GRANT, chưa thay đổi schema.

## MVP hiện hành

- MVP demo dùng session frontend trong `sessionStorage`; không có xác thực
  Backend hoặc phân quyền server-side.
- Backend ETL dùng connection riêng `ETL_DB_*`, chỉ cho phép `kltn_sim`,
  từ chối `postgres`, gọi `etl.load_all_months(date,date)`.
- `POST /api/v1/etl/runs` thực thi đồng bộ trong transaction, dùng
  `pg_try_advisory_xact_lock`, commit/rollback rõ ràng.
- Nhật ký dùng `etl.etl_run` và `etl.etl_run_validation`; ứng dụng báo
  `ETL_HISTORY_MISSING` khi chưa có bảng.
- Kiểm tra cốt lõi: số dòng Dimension/Fact, số kỳ, trùng grain và đối chiếu
  dư nợ gốc OLTP/Data Mart.
- Frontend có trang Quản lý ETL, kiểm tra điều kiện, xác nhận chạy,
  trạng thái, kết quả chất lượng và lịch sử.
- `docs/ETL_MVP_DATABASE.sql` chứa DDL/GRANT để người dùng review và chạy
  thủ công. Không chạy file SQL này trong workspace.

## 1. Mục tiêu ETL-01

- `docs/CURRENT_TASK.md` hiện ghi DEMO-002; yêu cầu hiện tại của người dùng
  rõ ràng là DEV-ETL-001/ETL-01, nên kế hoạch này chỉ khảo sát và không mở
  triển khai ETL-02 đến ETL-06.
- Xác định cơ chế xác thực và phân quyền hiện hành.
- Xác định file cần tạo/chỉnh sửa cho các giai đoạn ETL-02 đến ETL-06.
- Đề xuất kiến trúc execution service, transaction, concurrency và lịch sử.
- Xác định quyền PostgreSQL tối thiểu.
- Ghi rõ rủi ro và quyết định cần người dùng phê duyệt.

## 2. Kết luận khảo sát hiện hành

### 2.1. Xác thực và phân quyền

- Demo dùng session frontend trong `sessionStorage`.
- `USER_1`, `USER_2`, `USER_3` có role `REPORT_VIEWER`; `USER_4` có role
  `DATA_ADMIN`.
- `USER_4` là tài khoản ứng dụng, không phải PostgreSQL role.
- Frontend chọn USER_4 để mở layout quản trị.
- Backend ETL demo không xác thực request.
- CORS cho frontend cục bộ, method `GET/POST/OPTIONS`.

Kết luận: đây là demo cục bộ, không phải cơ chế bảo mật. Không dùng để
triển khai production hoặc cấp quyền thật.

### 2.2. Database

- `get_db()` là session read-only và không được thay đổi.
- Engine read-only kiểm tra `current_database()` là `kltn_sim`, đặt `SET TRANSACTION READ ONLY`, timeout ngắn.
- ETL cần kết nối riêng, vì không thể dùng `get_db()` để `CALL` procedure ghi Data Mart.
- Cấu hình ETL phải có DB name riêng và kiểm tra chặt `kltn_sim`; không dùng DB name do client gửi.
- Cần giữ read-only engine hiện hành cho reporting/source-data.

### 2.3. Routing và giao diện

- `App.tsx` mount `/reports` cho REPORT_VIEWER và layout quản trị cho DATA_ADMIN.
- `/etl` đã mount `EtlManagementPage`; các trang quản trị chưa triển khai
  vẫn dùng placeholder.
- Menu quản trị demo hiển thị theo layout DATA_ADMIN.

### 2.4. Procedure thực tế

Đã đọc metadata PostgreSQL chỉ đọc trên `kltn_sim`; không thực thi ETL. Kết quả:

| Procedure | Chữ ký thực tế | Kết luận |
|---|---|---|
| `etl.load_dimensions` | `IN p_from_date date, IN p_to_date date` | Nạp dim_date, customer, branch, loan product, contract, disbursement, debt group. |
| `etl.load_disbursement_month` | `IN p_month_end date` | Kiểm tra cuối tháng, dim_date, lịch/ngày phân loại, thu gốc vượt giải ngân; xóa/nạp fact disbursement; kiểm tra số dòng. |
| `etl.load_contract_month` | `IN p_month_end date` | Kiểm tra cuối tháng/dim_date; xóa/nạp fact contract. |
| `etl.load_qtdnd_month` | `IN p_month_end date` | Kiểm tra cuối tháng/dim_date; xóa/nạp fact QTDND. |
| `etl.load_all_months` | `IN p_first_month_end date, IN p_last_month_end date` | Gọi dimensions, sau đó lặp theo tháng và gọi 3 fact procedure. |

`load_all_months` thực tế:

1. Kiểm tra `p_first_month_end`/`p_last_month_end` không null và thứ tự hợp lệ.
2. Gọi `etl.load_dimensions(date_trunc('month', p_first_month_end)::date, p_last_month_end)`.
3. Sinh kỳ theo `generate_series`, gọi `load_disbursement_month`, `load_contract_month`, `load_qtdnd_month`.
4. Không có `COMMIT`, `ROLLBACK` hoặc báo tiến độ chi tiết.

Không có procedure `SECURITY DEFINER`; cả 5 procedure đều `SECURITY INVOKER`.

Lưu ý: `load_all_months` chỉ kiểm tra khoảng thứ tự, không kiểm tra `p_first_month_end` là cuối tháng. Backend phải chuẩn hóa tháng và kiểm tra cuối tháng trước khi gọi.

### 2.5. ETL Python tháng 11 trong Google Drive

Đã truy cập folder được chia sẻ, tải và giải nén `etl.zip`, rồi đọc 14 script
Python. Không chạy script và không kết nối database thật.

Các file đã đọc:

- Dimension: `etl_dim_branch.py`, `etl_dim_customer.py`, `etl_dim_date.py`,
  `etl_dim_debt_group.py`, `etl_dim_loan_contract.py`,
  `etl_dim_loan_disbursement.py`, `etl_dim_loan_product.py`.
- Fact: `etl_fact_contract_monthly.py`, `etl_fact_disbursement_monthly.py`,
  `etl_fact_qtdnd_monthly.py`.
- Verification: `verify_classification.py`, `verify_disbursement_base.py`,
  `verify_kpi22_misuse.py`, `verify_repayment_obligations.py`.

Kết luận nguồn Python:

- Các script đều kết nối `kltn_demo`, không phải `kltn_sim`.
- Username PostgreSQL bị hardcode là `postgres`; mật khẩu được nhập bằng
  `getpass()`. Không dùng cấu hình này trực tiếp cho FastAPI.
- Các script là ETL độc lập, không có orchestrator tổng thể, `.env`,
  auth `user4`, lịch sử run hoặc khóa concurrent.
- `etl_dim_date.py` chỉ nạp phạm vi cố định `2026-03-01` đến `2026-05-31`.
- `etl_fact_*` có `--dry-run`, nhưng `--dry-run` không thay thế kiểm thử
  integration trên `kltn_sim`.
- Các script Dimension có validation khác nhau; không nên coi các script
  Python là một engine thống nhất.

#### 2.5.1. Khác biệt Python và procedure SQL

Đã xác định các khác biệt cần review trước khi chọn engine:

1. **Phân bổ nghĩa vụ trả nợ**:
   - Python `etl_fact_disbursement_monthly.py` dùng phân bổ trực tiếp theo
     `schedule_detail_id` cho lịch hiệu lực tại T.
   - Procedure `load_disbursement_month` dùng waterfall theo tổng gốc/lãi đã thu
     và thứ tự kỳ nghĩa vụ.
   - Hai cách không được tuyên bố tương đương, đặc biệt khi trả trước hoặc
     cơ cấu lịch.
2. **Trạng thái hợp đồng**:
   - Python contract dùng `contract_status <> 'CANCELLED'`.
   - Procedure SQL chỉ nhận `contract_status = 'ACTIVE'`.
3. **Thiếu lịch sử phân loại**:
   - Python mặc định nhóm nợ 1 khi chưa có lịch sử.
   - Procedure SQL ném lỗi nếu giấy nhận nợ hợp lệ thiếu lịch sử phân loại
     hoặc lịch trả nợ tại T.
4. **Tập hợp khoản vay**:
   - Python fact disbursement có kiểm tra tập source/OLTP nhưng cũng có
     cơ chế lọc một số dòng sau merge.
   - Procedure SQL dùng filter `ACTIVE`/`POSTED` và kiểm tra count sau nạp.
5. **Giao dịch và rollback**:
   - Python dùng `engine.begin()` cho từng script hoặc một nhóm kỳ.
   - Procedure SQL nằm trong transaction do caller quản lý; FastAPI phải
     commit/rollback rõ ràng.
6. **Thứ tự nạp**:
   - Python không có orchestrator chạy dimensions → fact contract →
     fact disbursement → fact QTDND theo một quy trình thống nhất.
   - `load_all_months` hiện đã có thứ tự dimensions, disbursement, contract,
     QTDND trong một procedure.

#### 2.5.2. Hạn chế của script verification

- `verify_disbursement_base.py` và `verify_repayment_obligations.py` chỉ xét
  `transaction_type = 'REPAYMENT'`.
- ETL Python chính `etl_fact_disbursement_monthly.py` xét cả `REPAYMENT` và
  `PREPAYMENT`.
- Vì vậy hai script verification không đủ để chứng minh Python ETL chính
  tương đương với procedure SQL hoặc dữ liệu thực tế.
- Không có script verification riêng cho toàn bộ dimension/fact hoặc
  foreign key/references.

## 3. Kiến trúc đề xuất

### 3.1. Backend

Giữ nguyên:

- `app/core/database.py::get_db()`.
- Engine read-only hiện hành.
- API reporting/source-data hiện hành.

Thêm riêng:

- `get_etl_engine()` và `get_etl_db()` trong core database hoặc module ETL.
- Cấu hình `ETL_DB_HOST`, `ETL_DB_PORT`, `ETL_DB_NAME`, `ETL_DB_USER`, `ETL_DB_PASSWORD`.
- `ETL_DB_NAME` chỉ được phép là `kltn_sim`; sai database phải trả lỗi cấu hình an toàn.
- Kết nối ETL dùng `default_transaction_read_only=off`, statement timeout phù hợp tác vụ, lock timeout ngắn và pool riêng.
- `get_etl_db()` kiểm tra `current_database()` và mở transaction read-write.
- Không dùng `get_db()` cho ETL.

Module đề xuất:

```text
backend/app/modules/etl/
  router.py
  schemas.py
  service.py
  execution.py
  validation.py
  errors.py
  repository.py
  __init__.py
```

Trách nhiệm:

- `router.py`: API `/api/v1/etl`, dependency xác thực/phân quyền, Pydantic response.
- `schemas.py`: mode thực thi, trạng thái, pagination, validation, run detail.
- `service.py`: validate request, normalize tháng, gọi execution/repository.
- `execution.py`: transaction, advisory lock, `CALL` procedure cho phép, commit/rollback.
- `validation.py`: kiểm tra chất lượng sau ETL.
- `repository.py`: đọc/ghi lịch sử ETL.
- `errors.py`: error code và HTTP mapping an toàn.

### 3.2. Xác thực và permission

MVP demo không có dependency xác thực/permission Backend.

- Frontend chỉ điều hướng USER_4 vào layout quản trị.
- Backend ETL dùng actor demo `USER_4` trong nhật ký.
- Không coi sessionStorage hoặc role frontend là bảo mật.
- Khi triển khai production, phải bổ sung xác thực server-side riêng.

### 3.3. API

Giữ prefix `/api/v1/etl`, theo convention hiện hành:

- `GET /overview`
- `GET /procedures`
- `POST /validate`
- `POST /runs`
- `GET /runs`
- `GET /runs/{run_id}`
- `GET /runs/{run_id}/validation`

MVP demo không có permission Backend. `POST /runs` thực thi đồng bộ,
trả run detail sau khi transaction hoàn tất.

### 3.4. Thực thi

Gọi `etl.load_all_months` cho cả `ALL`, `MONTH_RANGE`, `SINGLE_MONTH`, để bảo toàn thứ tự hiện hành:

- `ALL`: backend truy vấn khoảng tháng nguồn thực tế, chuẩn hóa về cuối tháng đầu/cuối.
- `MONTH_RANGE`: backend chuẩn hóa `from_month`/`to_month` về cuối tháng.
- `SINGLE_MONTH`: `from_month = to_month = month_end`.

Không gọi SQL tùy ý từ Frontend. Không gọi procedure ngoài danh sách cho phép.

Không dùng 14 script Python trong Drive làm engine trực tiếp cho FastAPI:

- Chúng kết nối `kltn_demo`, không có cấu hình `kltn_sim`.
- Chúng không có auth/permission, run history hoặc advisory lock.
- Chúng không có orchestration chung và có khác biệt nghiệp vụ với procedure
  SQL.
- Nếu cần tái sử dụng logic Python, phải tách thành service có config,
  permission, transaction, logging và test; việc đó không thuộc ETL-01.

Ưu tiên dùng procedure SQL hiện hành vì đã xác minh chữ ký và thứ tự, đồng thời
đáp ứng yêu cầu không viết lại thuật toán ETL.

Transaction đề xuất:

1. Mở transaction read-write trên ETL connection.
2. Kiểm tra database là `kltn_sim`.
3. Thử `pg_try_advisory_xact_lock` bằng khóa cố định cho ETL.
4. Tạo run `PENDING` hoặc cập nhật `RUNNING`.
5. `CALL etl.load_all_months(:first_month_end, :last_month_end)`.
6. Commit nếu procedure thành công.
7. Rollback nếu có exception.
8. Cập nhật run `SUCCESS` hoặc `FAILED` bằng transaction lịch sử riêng, không trả stack trace.

Vì procedure không tự commit, `CALL` và toàn bộ child procedure nằm trong cùng transaction. Nếu exception xảy ra, rollback toàn bộ ETL. Không tự sửa procedure.

Concurrency:

- Dùng PostgreSQL advisory lock, không chỉ dùng biến trong process.
- Khóa transaction-level `pg_try_advisory_xact_lock` phù hợp với transaction ETL.
- Nếu khóa bị chiếm, trả `409 ETL_ALREADY_RUNNING`.
- Không bổ sung hủy; không có cơ chế hủy transaction an toàn.

Progress:

- Không giả lập phần trăm.
- `current_step` chỉ có thể ghi `etl.load_all_months` nếu thực tế đang gọi procedure đó.
- Không ghi từng procedure con vì `load_all_months` không cung cấp callback/progress.
- Frontend chỉ hiển thị trạng thái PENDING/RUNNING/SUCCESS/FAILED và bước tổng thể.

### 3.5. Nhật ký run và admission control

- `PENDING`/`RUNNING` phải được commit trong transaction lịch sử riêng,
  không nằm trong transaction Data Mart. Frontend polling phải nhìn thấy
  trạng thái ngay cả khi transaction ETL còn đang chạy.
- `SUCCESS` chỉ được ghi sau transaction Data Mart commit thành công.
- Nếu backend khởi động lại khi run đang `RUNNING`, cần có reconciliation
  khi startup hoặc lần polling:
  - Không được tự đổi `RUNNING` thành `SUCCESS`.
  - Ghi `FAILED`/`INTERRUPTED` với error code an toàn hoặc để trạng thái
    `RUNNING` nhưng có `heartbeat_at`/timeout để review.
- Admission control:
  - `POST /runs` trả `202` khi run được tạo và admission thành công.
  - Trả `409` nếu advisory lock đang bị chiếm hoặc run khác đang hoạt động.
  - Không trả `202` nếu chưa có run record hoặc chưa xác nhận lock.
- Không ghi phần trăm tiến độ. `current_step` chỉ được cập nhật khi có bước
  thực tế; `load_all_months` không cung cấp callback từng procedure con.

## 4. Lịch sử bền vững đề xuất

Đề xuất hai bảng trong schema `etl`. DDL chỉ là đề xuất; chưa được phê duyệt và chưa chạy migration.

### 4.1. `etl.etl_run`

```sql
CREATE TABLE etl.etl_run (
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
    duration_ms bigint,
    error_code text,
    error_message text,
    quality_status text NOT NULL DEFAULT 'NOT_CHECKED'
        CHECK (quality_status IN ('NOT_CHECKED', 'PASSED', 'WARNING', 'FAILED')),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT etl_run_period_order CHECK (first_month_end <= last_month_end),
    CONSTRAINT etl_run_finished_after_started
        CHECK (finished_at IS NULL OR started_at IS NULL OR finished_at >= started_at)
);

CREATE INDEX etl_run_created_at_idx ON etl.etl_run (created_at DESC);
CREATE INDEX etl_run_status_created_at_idx ON etl.etl_run (status, created_at DESC);
```

DDL trên là đề xuất để review, không phải migration.

### 4.2. `etl.etl_run_validation`

```sql
CREATE TABLE etl.etl_run_validation (
    run_id uuid NOT NULL REFERENCES etl.etl_run(run_id) ON DELETE CASCADE,
    check_code text NOT NULL,
    status text NOT NULL CHECK (status IN ('PASSED', 'WARNING', 'FAILED')),
    expected_value text,
    actual_value text,
    message text,
    checked_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_id, check_code)
);
```

Nội dung DDL cần được DBA duyệt. Không tạo bảng, sequence, role, extension hoặc migration trong ETL-01.

`etl_run_validation` cần định danh riêng và kỳ kiểm tra:

- `run_id`: phiên ETL liên kết.
- `check_code`: mã ổn định, ví dụ `DIM_ROW_COUNTS`,
  `FACT_GRAIN_DUPLICATES`, `FACT_FOREIGN_KEYS`, `PRINCIPAL_RECONCILIATION`.
- `period_end`: kỳ dữ liệu được kiểm tra; không chỉ dùng `run_id`.
- `target_object`: schema/table hoặc object được kiểm tra.
- `severity`: `ERROR` hoặc `WARNING`.
- `status`: `PASSED`, `WARNING`, `FAILED`.
- `expected_value`, `actual_value`, `message`, `checked_at`.

Định danh này phải được DBA duyệt trước migration.

## 5. Kiểm tra chất lượng sau ETL

Trạng thái thực thi thành công không đồng nghĩa dữ liệu đạt chất lượng. Tách hai trạng thái:

- `run.status`: kết quả `CALL` procedure và transaction.
- `run.quality_status`: kết quả kiểm tra chất lượng.

Kiểm tra đề xuất:

- Số dòng từng dimension và fact.
- Số kỳ dữ liệu nạp.
- Trùng khóa grain từng fact.
- Foreign key/references bị thiếu.
- Đối chiếu dư nợ gốc OLTP và Data Mart tại cùng kỳ.
- Sai lệch dữ liệu và kết quả chi tiết theo từng check.

Đã xác định khác biệt Python tháng 11 và procedure SQL tháng 12 ở phân bổ
nghĩa vụ, trạng thái hợp đồng, thiếu phân loại và tập hợp khoản vay. Chưa có
đối chiếu dữ liệu đầu-cuối hoặc test tương đương. Không tuyên bố hai phiên bản
tương đương.

Các script verification trong Drive chỉ là nguồn tham chiếu và không đủ để
chứng minh chất lượng:

- Chỉ kiểm tra một phần metric, không bao quát toàn bộ dimension/fact.
- `verify_disbursement_base.py` và `verify_repayment_obligations.py` chỉ xét
  `REPAYMENT`, trong khi ETL Python chính xét cả `REPAYMENT` và `PREPAYMENT`.
- Không có kiểm tra trùng khóa grain, foreign key hoặc sai lệch toàn bộ.

## 6. Quyền PostgreSQL cần thiết

Chưa cấp quyền, chưa tạo role. Đây là danh sách tối thiểu cần DBA xác nhận:

- `USAGE ON SCHEMA oltp, datamart, etl`.
- `EXECUTE` trên 5 procedure ETL:
  - `etl.load_dimensions(date,date)`
  - `etl.load_disbursement_month(date)`
  - `etl.load_contract_month(date)`
  - `etl.load_qtdnd_month(date)`
  - `etl.load_all_months(date,date)`
- `SELECT` trên tất cả bảng OLTP mà procedure đọc.
- `SELECT`, `INSERT`, `UPDATE`, `DELETE` trên bảng Data Mart mà procedure ghi.
- `SELECT` trên dimension Data Mart mà procedure đọc.
- `SELECT`/`INSERT`/`UPDATE` trên `etl.etl_run` và `etl.etl_run_validation` nếu lịch sử nằm cùng role ETL.
- Không cấp `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, quyền trên `postgres`, hoặc quyền ghi OLTP.

Vì procedure là `SECURITY INVOKER`, role thực thi phải có đủ quyền trên cả source và target. Nếu DBA chọn role khác cho lịch sử, cần tách role và xác nhận quyền.

### 6.1. Kết quả metadata PostgreSQL chỉ đọc

Đã kiểm tra metadata `kltn_sim` với role `postgres` để xác định ACL hiện hành:

- `PUBLIC EXECUTE` đang bật cho 5 procedure ETL (`proacl IS NULL`).
- `PUBLIC USAGE` trên schema `oltp`, `datamart`, `etl` hiện là `false`.
- Các bảng Data Mart/OLTP hiện có `relacl IS NULL`; không chứng minh quyền
  của role ETL tương lai.
- Bảng Dimension có 6 identity sequence:
  `dim_branch_branch_sk_seq`, `dim_customer_customer_sk_seq`,
  `dim_debt_group_debt_group_sk_seq`, `dim_loan_contract_contract_sk_seq`,
  `dim_loan_disbursement_disbursement_sk_seq`,
  `dim_loan_product_product_sk_seq`.
- `PUBLIC USAGE` trên 6 sequence hiện là `false`.
- Role `kltn_etl_executor` phải được cấp `USAGE` trên schema và `USAGE`
  trên sequence identity khi `load_dimensions` insert không chỉ định surrogate
  key.
- Nếu DBA thay đổi default privileges, cần kiểm tra lại `PUBLIC EXECUTE`,
  schema USAGE và sequence USAGE; không suy ra quyền từ ACL owner.

Quyền thực tế cần DBA xác nhận theo DDL và role inheritance:

- `USAGE ON SCHEMA oltp, datamart, etl`.
- `EXECUTE` trên 5 procedure ETL.
- `SELECT` trên bảng OLTP được procedure đọc.
- `SELECT`, `INSERT`, `UPDATE`, `DELETE` trên bảng Data Mart được procedure
  ghi; `SELECT` trên dimension Data Mart được procedure đọc.
- `USAGE, SELECT` trên 6 identity sequence của Dimension.
- Quyền bảng/sequence của `etl.etl_run` và `etl.etl_run_validation` nếu
  lịch sử nằm cùng role ETL; cần `SELECT`, `INSERT`, `UPDATE`, `DELETE`,
  và sequence/identity privilege nếu có.
- Không cấp `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, quyền ghi OLTP hoặc
  quyền trên database `postgres`.

## 7. File dự kiến

Chỉ cập nhật kế hoạch trong ETL-01. File dự kiến cho giai đoạn sau:

### Backend

- `backend/app/core/config.py`: cấu hình ETL DB.
- `backend/app/core/database.py`: thêm engine/session ETL riêng, không sửa `get_db()`.
- `backend/app/main.py`: đăng ký router ETL.
- `backend/app/main.py`: CORS cho phép `GET/POST/OPTIONS` trong demo cục bộ.
- `backend/app/modules/etl/__init__.py`
- `backend/app/modules/etl/router.py`
- `backend/app/modules/etl/schemas.py`
- `backend/app/modules/etl/service.py`
- `backend/app/modules/etl/execution.py`
- `backend/app/modules/etl/repository.py`
- `backend/app/modules/etl/validation.py`
- `backend/app/modules/etl/errors.py`
- `backend/tests/test_etl_*.py`: mock transaction, procedure allow-list,
  normalize tháng, history và validation.

### Frontend

- `frontend/src/pages/EtlManagementPage.tsx`
- `frontend/src/services/etlApi.ts`
- `frontend/src/types/etl.ts`
- `frontend/src/auth/session.ts`: session demo USER_4.
- `frontend/src/auth/RouteGuard.tsx`: route ETL theo role demo frontend.
- `frontend/src/App.tsx`: mount route ETL.
- `frontend/src/layouts/MainLayout.tsx` hoặc layout hiện hành: tích hợp menu ETL theo architecture được duyệt.

### Tài liệu

- `docs/ETL_IMPLEMENTATION_PLAN.md`: kế hoạch này.
- `backend/.env.example`: mẫu cấu hình ETL DB, không chứa secret.
- `docs/TESTING_GUIDE.md`: bổ sung mock/integration ETL sau khi triển khai.

## 8. Rủi ro và quyết định cần phê duyệt

1. **Demo không có xác thực Backend.** Không dùng cho production.
2. **USER_4 đã là tài khoản ứng dụng.** Không phải PostgreSQL role; role DB riêng là `kltn_etl_executor`.
3. **Không có bảng lịch sử.** Cần DBA duyệt DDL và migration.
4. **Không có cơ chế background queue bền vững.** Cần quyết định synchronous request hay background task demo; phải tránh giả lập tiến độ.
5. **Khoảng toàn bộ chưa có quy tắc nguồn.** Cần xác định nguồn thời gian authoritative cho `ALL_DATA`.
6. **Python ETL tháng 11 và procedure SQL tháng 12 khác nhau.** Cần đối chiếu logic trước khi tuyên bố tương đương.
   - Đã xác định khác biệt phân bổ nghĩa vụ, filter trạng thái hợp đồng,
     xử lý thiếu phân loại và tập hợp khoản vay.
   - Cần test dữ liệu mô phỏng có trả trước/cơ cấu để xác định phiên bản
     chuẩn hoặc quy tắc tương thích.
   - Constraint thực tế `oltp.loan_contract.contract_status` chỉ cho phép
     `ACTIVE` hoặc `CANCELLED`. Vì vậy `<> 'CANCELLED'` tương đương
     `= 'ACTIVE'` trên dữ liệu hợp lệ; nhưng vẫn cần giữ rule hiện hành của
     procedure SQL và không suy luận khi dữ liệu vi phạm constraint.
   - Chưa xác nhận logic DPD/gốc quá hạn của SQL tương đương bản Python.
7. **Role ETL chưa được cấp.** Cần DBA xác nhận role tối thiểu và cách lưu cấu hình.
8. **Quality checks chưa có ngưỡng chấp nhận.** Cần duyệt check_code, severity và điều kiện PASSED/WARNING/FAILED.
9. **Frontend đã có route ETL demo.** Cần kiểm thử browser/localhost với cấu hình thật trước bàn giao.

## 9. Kiểm thử ETL-01

- `git status --short --branch`: worktree sạch trước khi tạo plan.
- Metadata PostgreSQL: chỉ đọc, database `kltn_sim`, xác minh 5 procedure và chữ ký.
- Đã đọc 14 script Python trong `etl.zip` từ Google Drive; không chạy script,
  không kết nối `kltn_demo` hoặc `kltn_sim`.
- Không chạy pytest/build vì ETL-01 chỉ là tài liệu.
- Không chạy ETL, migration, seed, dump, restore hoặc ghi DB.
- Không thay đổi `.env`, role hoặc schema.

## 10. Tiêu chí dừng ETL-01

- Kế hoạch đã ghi rõ hiện trạng, architecture, quyền, lịch sử, rủi ro và file dự kiến.
- Không có code nghiệp vụ hoặc migration.
- Người dùng/ChatGPT review kế hoạch trước ETL-02.
