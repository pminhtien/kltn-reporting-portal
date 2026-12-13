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
