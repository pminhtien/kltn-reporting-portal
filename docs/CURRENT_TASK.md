# Nhiệm vụ hiện hành: DEMO-002 — Báo cáo quản trị dạng bảng

Ngày cập nhật 13/12/2026. Giữ nguyên luồng DEMO-001 và dashboard hiện tại.

## Mục tiêu

Bổ sung tab Báo cáo dạng bảng bên cạnh Dashboard cho cả ba User. Module dùng chung,
triển khai hoàn chỉnh BC01 từ Data Mart và chuẩn bị danh mục BC02–BC05 chưa triển khai.

## Phạm vi đã triển khai

1. Trang `/reports` có hai tab:
   - Dashboard: giữ nguyên phương thức hiển thị của từng User.
   - Báo cáo dạng bảng: module dùng chung cho cả ba User.
2. Tab Dashboard được giữ mounted khi chuyển tab để bảo toàn iframe/dashboard.
3. BC01 có:
   - Dropdown loại báo cáo, BC02–BC05 hiển thị chưa triển khai.
   - Bộ lọc kỳ báo cáo, chi nhánh, loại khách hàng, sản phẩm, tìm kiếm.
   - Tra cứu, làm mới, xuất Excel.
   - Ant Design Table cố định header, cuộn ngang, phân trang 20/50/100.
   - Dòng tổng cộng trên toàn bộ dữ liệu thỏa mãn bộ lọc.
4. Backend FastAPI module `reporting` riêng:
   - `GET /api/v1/reporting/bc01/filter-options`.
   - `GET /api/v1/reporting/bc01`.
   - SELECT chỉ đọc, SQL tham số hóa, allow-list sort, phân trang.
   - Không phụ thuộc module `source_data`.
5. Xuất `.xlsx` tại trình duyệt, chứa tên báo cáo, kỳ, bộ lọc, tiêu đề cột,
   dữ liệu toàn bộ theo bộ lọc và dòng tổng cộng.

## Nguồn dữ liệu BC01

Data Mart `datamart.fact_disbursement_monthly` có grain
`disbursement_sk` × tháng. Các trường dùng:

- `ending_principal_balance`.
- `monthly_disbursed_amount`.
- `monthly_principal_collected`.

BC01 xác định:

- Dư nợ đầu kỳ = dư nợ cuối kỳ của tháng liền trước kỳ báo cáo.
- Giải ngân trong kỳ = tổng `monthly_disbursed_amount` trong kỳ.
- Thu gốc trong kỳ = tổng `monthly_principal_collected` trong kỳ.
- Dư nợ cuối kỳ = dư nợ cuối kỳ của tháng kết thúc kỳ.
- Biến động dư nợ = dư nợ cuối kỳ − dư nợ đầu kỳ.

Đã kiểm tra công thức trên 1.597 dòng fact hiện có:

`dư đầu kỳ + giải ngân − thu gốc = dư cuối kỳ`

Không cộng snapshot dư nợ qua nhiều tháng. Chỉ lấy dữ liệu hợp đồng ACTIVE
và giấy nhận nợ POSTED theo quy tắc nghiệp vụ hiện hành.

## Chưa triển khai

- BC02–BC05 chỉ có trong dropdown và được đánh dấu chưa triển khai.
- Không thay đổi dashboard Power BI, logic đăng nhập, đăng xuất hoặc phân quyền.
- Không thêm chức năng quản trị, schema, ETL hoặc ghi dữ liệu.

## Kiểm thử

- `backend/.venv/Scripts/python.exe -m pytest -q`: toàn bộ test backend.
- `frontend/npm run build`: TypeScript + Vite production build.
- Kiểm tra read-only localhost BC01 qua API:
  - Kỳ 2026-10-01 → 2026-10-01.
  - Tổng 180 giấy nhận nợ.
  - Trang 20 dòng, 9 trang.
  - Tổng dư nợ cuối kỳ 106.657.094.250 VND.

Không chạy migration, seed, ETL, dump hoặc ghi PostgreSQL.
