# Phần mềm báo cáo — Giai đoạn 1

Bộ khung mới v0.1.0 theo SPEC-001 và D-003–D-007 đã phê duyệt ngày 12/12/2026. Đây là hiện thực độc lập, không phải bản vá trực tiếp 21 file Gemini trước đó (chưa có mã gốc trong kho). Chỉ dành cho máy phát triển cục bộ và dữ liệu mô phỏng. Không có xác thực, phân quyền nghiệp vụ, dashboard BC01–BC05 hoặc luồng chạy ETL.

## Chức năng

- Khung 8 phân hệ tiếng Việt; chỉ Tổng quan hoạt động, 7 phân hệ khác ghi rõ chưa triển khai.
- React + TypeScript + Vite + Ant Design + React Router; FastAPI + SQLAlchemy + Psycopg 3.
- Hai health endpoint, chỉ truy vấn metadata PostgreSQL.
- Cấu hình bằng `.env` cục bộ; không chứa mật khẩu hay dữ liệu khóa luận.

## 1. Yêu cầu môi trường

Python 3.11+, Node.js phù hợp với Vite 6 và các thư viện đã chọn, npm, Git, PostgreSQL 17 có database `kltn_sim`. Chưa xác nhận cài đặt trên môi trường Windows của bạn. Các dependency dùng khoảng phiên bản trong major đã chọn; tạo và commit lockfile sau khi `npm install` thành công. Không coi gói này là ứng dụng production.

## 2. Cấu hình backend (PowerShell trên Windows)

Mở terminal tại thư mục gốc `kltn-reporting-portal`:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
notepad .env
```

Điền `DB_USER` và `DB_PASSWORD` bằng thông tin kết nối cục bộ được phép sử dụng. Ví dụ cấu hình đã có trong `.env.example`; không gửi mật khẩu cho AI, không đưa `.env` vào Drive hoặc GitHub. Ưu tiên database role riêng được cấp quyền đọc tối thiểu. Không tạo role hay thay đổi quyền tự động. `DB_NAME=kltn_sim`; ứng dụng sẽ báo không sẵn sàng nếu kết nối sai database. Nếu mật khẩu chứa `#` hoặc ký tự đặc biệt, dùng cú pháp dotenv có dấu ngoặc kép, escape đúng nếu cần. Không đổi `DB_NAME` để bypass kiểm tra.

Khởi động từ thư mục `backend`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 3. Khởi động frontend

Mở terminal thứ hai tại thư mục gốc:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Mở `http://127.0.0.1:5173`. Không dùng `localhost` thay thế nếu chưa cấu hình CORS tương ứng. Không mở host `0.0.0.0` hoặc công khai cổng khi chưa có xác thực. Frontend mặc định gọi `http://127.0.0.1:8000`.

## 3.1. Cấu hình ETL MVP

Sau khi DBA review, chạy thủ công `docs/ETL_MVP_DATABASE.sql` trên database
`kltn_sim`. File này tạo bảng nhật ký, role `kltn_etl_executor` và GRANT
cần thiết; không chứa mật khẩu. Đặt mật khẩu role ngoài repository rồi điền
`ETL_DB_PASSWORD` trong `backend/.env`.

Không dùng tài khoản `postgres` cho ETL. Backend từ chối `ETL_DB_USER=postgres`
và chỉ cho phép `ETL_DB_NAME=kltn_sim`. Nếu chưa tạo bảng nhật ký hoặc chưa
đủ quyền, API ETL trả điều kiện còn thiếu thay vì chạy ETL.

`ETL_DEFAULT_FROM_MONTH=2025-01-01` và `ETL_DEFAULT_TO_MONTH=2026-10-01`
định nghĩa phạm vi mặc định của chế độ nạp toàn bộ.

### Sử dụng Quản lý ETL

1. Chọn `USER_4` trên màn hình đăng nhập demo.
2. Mở `/etl`; `USER_1`–`USER_3` không được truy cập trang quản trị.
3. Chọn nạp toàn bộ, khoảng tháng hoặc một tháng.
4. Nhấn **Kiểm tra điều kiện**, sau đó nhấn **Chạy ETL** và xác nhận.
5. Kết quả thực thi, chất lượng dữ liệu và lịch sử được hiển thị trên cùng trang.

Khi chưa chạy `docs/ETL_MVP_DATABASE.sql` hoặc chưa cấp quyền `kltn_etl_executor`,
Backend trả điều kiện còn thiếu. Không chạy ETL thật từ chế độ test.

## 4. Health API

| Endpoint | Kết quả |
|---|---|
| GET /api/v1/health/live | 200, `{"status":"alive"}`; không truy vấn DB |
| GET /api/v1/health/ready | 200 khi đúng DB, phiên chỉ đọc và thấy đủ schema/đối tượng bắt buộc; 503 với JSON có cấu trúc khi chưa sẵn sàng |

Readiness trả `status`, `database` (`connected`, `name`, `read_only`), `schemas` (`name`, `exists`, `table_count`, `procedure_count`, `missing_objects`), `error_code`. `null` là chưa xác định; `schemas: []` là chưa đọc được metadata, không phải 0 bảng. `exists` và số đối tượng được tính từ `information_schema` theo quyền nhìn thấy của tài khoản. Procedure đếm theo các hàng routine loại PROCEDURE; đối tượng bắt buộc kiểm tra theo tên từ DDL, không xác minh chữ ký/body của procedure hoặc quyền SELECT trên mọi bảng. Số lượng live có thể lớn hơn mốc dump (24 bảng OLTP, 10 bảng Data Mart, 5 procedure ETL); không hardcode chúng thành kết quả API. Readiness không chứng nhận ETL/KPI đúng hoặc dữ liệu đầy đủ.

Kết nối có timeout 5 giây, pool timeout 5 giây, statement timeout 3 giây và lock timeout 2 giây. Phiên mặc định read-only; health service kiểm tra `transaction_read_only` trước khi đọc metadata. Chỉ có câu SELECT cố định, không CALL, DDL/DML hoặc SQL do client nhập. Cơ chế này là lớp bảo vệ của ứng dụng, không thay thế quyền DB tối thiểu. Không đưa thông tin ngoại lệ thô ra API/log do service tạo. Khi chưa thiết lập tài khoản, readiness trả mã DB_NOT_CONFIGURED; backend liveness vẫn hoạt động.

## 5. Kiểm thử

Từ thư mục `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/live
# curl.exe hiển thị cả HTTP 503 và nội dung JSON của readiness
curl.exe -i http://127.0.0.1:8000/api/v1/health/ready
```

Từ `frontend`:

```powershell
npm run build
```

Bài test Python dùng fake connection, không kết nối DB thật, không ghi dữ liệu. Nghiệm thu cục bộ bổ sung:

1. Backend và frontend chạy, `live=200`.
2. Kết nối đúng `kltn_sim`, `ready=200`, số đối tượng thực tế hiển thị từ API, read_only=true.
3. Đổi tạm cấu hình kết nối backend sang cổng không có dịch vụ, restart backend: live 200, ready 503; giao diện phân biệt rõ hai trạng thái. Không tắt dịch vụ dùng chung hoặc sửa dữ liệu.
4. Dừng backend cục bộ: giao diện báo không truy cập được API và trạng thái DB chưa xác định.
5. Kiểm tra trường hợp sai DB/thiếu schema bằng mock hoặc bản sao được phép; không xóa schema/bảng thật để thử.
6. Frontend build thành công, điều hướng đủ 8 phân hệ; không có dữ liệu giả hoặc chức năng nghiệp vụ giả.
7. Không có secret trong git diff, log API hoặc gói bàn giao; xác minh quyền DB thực tế trước khi mở rộng.

## 6. Quản lý phiên bản

Repository đích: `pminhtien/kltn-reporting-portal` (phải là Private và được cấp quyền). Nếu repo đã có README hoặc code, clone trước, thêm file, xem `git diff`/`git status`, không force push hay xóa code hiện có. Không commit file `.env`, dump SQL, backup, PBIX hoặc dữ liệu khách hàng. Google Drive chỉ quản lý bối cảnh, quyết định, nhiệm vụ và kết quả AI.

## 7. Giới hạn và hướng tiếp theo

Chưa chọn ETL chuẩn, chưa đối soát Python ETL với PL/pgSQL, chưa chốt quan hệ Web_App với Power BI, chưa triển khai RBAC, chưa có thử nghiệm trên `kltn_sim` thực tế. Sau khi DEV-001 được chạy thử, Gemini review mã nguồn và người dùng duyệt kết quả trước khi mở giai đoạn 2.
