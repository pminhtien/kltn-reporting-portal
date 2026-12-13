# Bối cảnh và kiến trúc
Bản bàn giao kỹ thuật 13/12/2026, rút gọn từ quyết định D-002–D-007 và code hiện hành. Không phải tài liệu nội bộ ngân hàng.

## Mục tiêu
Hệ thống báo cáo quản trị dựa trên Data Mart phục vụ kiểm soát tín dụng sau giải ngân; môi trường học tập với dữ liệu mô phỏng VND, không kết nối Core Banking thật. Quản trị dữ liệu, khai thác báo cáo và hỗ trợ quyết định; không phê duyệt khoản vay, thu nợ hoặc hạch toán.

## Kiến trúc đã duyệt
Modular monolith: React/TypeScript/Vite/Ant Design/React Router; FastAPI/SQLAlchemy/Psycopg 3; PostgreSQL 17 kltn_sim. 8 menu tiếng Việt: Tổng quan, Dữ liệu nguồn, Data Mart, Quản lý ETL, Kiểm thử dữ liệu, Báo cáo quản trị, Nhật ký hệ thống, Cấu hình. v0.1.0 chỉ Tổng quan live; còn lại placeholder. DEV-002 mở rộng Dữ liệu nguồn, frontend route /source; API /api/v1/source-data. Health router hiện có prefix /api/v1/health; main đăng ký router không dùng settings.api_v1_prefix. Kiểm tra code thực tế trước sửa.
Health live độc lập DB; ready kiểm tra DB đúng tên, read-only, schema và đối tượng bắt buộc. Không hardcode số đếm. FIX-01 get_db() kiểm tra current_database(), transaction read-only và cleanup, timeout engine 3s, lock 2s, connect/pool 5s. Giữ cấu hình cục bộ đang hoạt động.
Mốc nguồn: 24 bảng OLTP, 7 dimension + 3 fact trong datamart, 5 procedure etl; 22 tháng 01/2025–10/2026. Các số đếm là mốc thiết kế, không phải kết quả truy vấn live.
Chưa chốt RBAC, đăng nhập, production, quan hệ Power BI, ETL chuẩn. Không tự triển khai. Repo hiện public, chỉ tài liệu kỹ thuật không nhạy cảm; không đổi visibility.
