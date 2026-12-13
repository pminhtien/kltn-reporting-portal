# Nhiệm vụ hiện hành: USER4-MVP — Hoàn thiện chức năng User 4

Ngày cập nhật: 14/12/2026.

## Mục tiêu

Hoàn thiện MVP phân hệ Data Mart và Kiểm thử dữ liệu cho USER_4, kế thừa
cơ chế ETL hiện hành.

## Phạm vi

1. Backend Data Mart:
   - Tổng quan 7 Dimension và 3 Fact.
   - Danh sách bảng, số dòng, mô tả, grain, kỳ dữ liệu và thời điểm nạp nếu có.
   - Xem dữ liệu từng bảng với tìm kiếm, lọc cột/kỳ và phân trang.
   - Bảng/cột phải nằm trong allow-list; truy vấn chỉ đọc.
2. Backend Kiểm thử dữ liệu:
   - Tổng quan kết quả chất lượng từ lịch sử ETL.
   - Tra cứu theo kỳ, bảng, quy tắc và trạng thái.
   - Trả kỳ vọng, thực tế, sai lệch và thông báo.
   - Không viết lại logic kiểm tra chất lượng; dùng lịch sử do `quality.py` tạo.
3. Nhật ký hệ thống:
   - Tận dụng `etl.etl_run` và `etl.etl_run_validation`.
   - Hiển thị thời gian, người thực hiện, tác vụ, trạng thái, thời lượng và lỗi.
   - Bộ lọc, phân trang và chi tiết phiên.
   - Ghi rõ phạm vi chỉ gồm sự kiện ETL thực tế.
4. Cấu hình:
   - Hiển thị kết nối, database, phạm vi dữ liệu, thông tin ETL và chế độ báo cáo.
   - Chỉ đọc, không hiển thị secret hoặc DSN.
5. Frontend:
   - Thay placeholder `/source`, `/data-mart`, `/quality`, `/logs`, `/settings`.
   - Giữ phong cách Ant Design hiện hành.
   - Việt hóa trạng thái và thông báo lỗi.
6. ETL-FIX:
   - Dùng `CAST(:first AS date)` / `CAST(:last AS date)` trong quality.
   - Kiểm tra đầy đủ khóa ngoại của 3 Fact.
   - Kiểm tra object/sequence trước quyền PostgreSQL.
   - React key bao gồm kỳ để tránh trùng khi nhiều kỳ.

## Ràng buộc

- Không thay đổi schema, KPI, stored procedure hoặc chức năng USER_1–3.
- Không chạy ETL thật, DDL, DML hoặc ghi database.
- Không sửa `.env`, commit, push hoặc merge.
- SQL tham số hóa; allow-list bảng/cột; kết nối chỉ đọc.
- Không giả lập dữ liệu hoặc tiến độ.
- Không tự thực thi GRANT; chỉ cập nhật hướng dẫn SQL.

## Kiểm thử

- Backend pytest toàn bộ với mock Session/DBAPI.
- Frontend `npm run build`.
- Kiểm tra `git diff --check`.
- Không chạy integration thật hoặc ETL.

## Vận hành ETL local — chẩn đoán hiện tại

- `backend/.env` có `DB_USER=postgres` cho kết nối chỉ đọc hiện hành.
- `backend/.env` chưa có `ETL_DB_USER`/`ETL_DB_PASSWORD`; API ETL trả
  `ETL_DB_CONFIGURATION_INVALID`.
- PostgreSQL `kltn_sim` có đủ 5 procedure ETL:
  `load_all_months`, `load_contract_month`, `load_dimensions`,
  `load_disbursement_month`, `load_qtdnd_month`.
- Role `kltn_etl_executor` không tồn tại trong PostgreSQL local.
- Hai bảng `etl.etl_run` và `etl.etl_run_validation` chưa tồn tại.
- Không chạy DDL/DML/ETL; người dùng phải chạy thủ công
  `docs/ETL_MVP_DATABASE.sql` sau khi DBA duyệt, rồi điền
  `ETL_DB_USER=kltn_etl_executor` và mật khẩu do DBA cấp vào `backend/.env`.
- Giao diện ETL đã tách lỗi tổng quan và lỗi lịch sử; khi API không tải được,
  hiển thị `—`/“Chưa tải được” thay vì giả định số 0 và đưa ra hướng dẫn.

### Chuẩn bị thiết lập local — 14/12/2026

- Đã đối chiếu metadata/procedure trên kltn_sim bằng transaction chỉ đọc:
  24 OLTP, 7 Dimension, 3 Fact, 5 procedure SECURITY INVOKER, 6 sequence;
  role ETL và hai bảng nhật ký vẫn chưa có. Không chạy DDL/DML/ETL.
- Script SQL đã thêm transaction, kiểm tra database/object và role tồn tại;
  chạy lại giữ mật khẩu/dữ liệu, bỏ thu hồi quyền PUBLIC để không ảnh hưởng
  tài khoản khác. Chưa thực thi script nên chưa xác nhận runtime DDL/GRANT.
- Overview đếm catalog thay vì information_schema để role ETL có SELECT
  17 bảng nguồn vẫn hiển thị đúng tổng 24 bảng OLTP, không mở rộng quyền đọc.
- Hướng dẫn pgAdmin, biến ETL_DB_* và nghiệm thu tại
  [ETL_LOCAL_SETUP.md](./ETL_LOCAL_SETUP.md). Không sửa .env.
- Kiểm tra: pytest mock 102 passed (1 cảnh báo Starlette/httpx), frontend
  build exit 0 (cảnh báo chunk >500 kB). API overview/runs/validate và UI
  với role mới chờ người dùng thiết lập; không POST /etl/runs khi chưa xác nhận.
