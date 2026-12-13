# Nhiệm vụ hiện hành: ETL-FIX-01 — Hoàn thiện cơ chế thực thi ETL của User 4

Ngày cập nhật: 13/12/2026.

## Mục tiêu

Hoàn thiện cơ chế thực thi ETL demo cho USER_4, kế thừa module ETL hiện hành.

## Phạm vi

1. Advisory lock phải được giữ trong toàn bộ ETL và kiểm tra chất lượng.
2. Transaction Data Mart và trạng thái SUCCESS phải commit nhất quán.
3. Lỗi thực thi và lỗi kiểm tra chất lượng phải được phân biệt.
4. Reconciliation chỉ được chạy khi startup hoặc thao tác rõ ràng; không DML trong API GET.
5. Không đánh dấu FAILED nhầm phiên RUNNING đang được một process khác giữ lock.
6. Kiểm tra `current_database()` trước mọi thao tác ghi, kể cả ghi nhật ký.
7. Chuẩn hóa lỗi dependency, kết nối, đồng thời và run_id không tồn tại.

## Ràng buộc

- Giữ `get_db()` và read-only engine hiện hành.
- Giữ thực thi đồng bộ và `etl.load_all_months(date,date)`.
- Không thay đổi schema, KPI hoặc chức năng USER_1–3.
- Không chạy ETL thật, DDL, DML hoặc sửa `.env`.
- Không commit/push/merge.

## Kiểm thử

- Mock transaction commit/rollback.
- Mock advisory lock giữ xuyên quality.
- Mock current_database trước ghi nhật ký.
- Mock reconciliation không đánh dấu phiên đang chạy.
- Mock GET không gọi reconciliation DML.
- Mock run_id không tồn tại trả HTTP 404.
- Chạy toàn bộ backend pytest.
- Kiểm tra git diff.
