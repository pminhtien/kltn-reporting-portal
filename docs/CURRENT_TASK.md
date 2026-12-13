# Nhiệm vụ hiện hành: DEMO-001 — Đăng nhập và không gian xem báo cáo

Ngày bàn giao 13/12/2026. Chủ dự án đã phê duyệt thay thế nhiệm vụ FIX-02–06.
Giữ nguyên mã nguồn đã phát triển; tạm hoãn chức năng quản trị và PostgreSQL.

## Mục tiêu
Xây dựng giao diện web localhost phục vụ người xem báo cáo, gồm đăng nhập mô phỏng,
sessionStorage, route guard, layout chung và ba phương thức xem báo cáo.

## Phạm vi bắt buộc

1. Trang `/login`: tiêu đề "HỆ THỐNG BÁO CÁO QUẢN TRỊ", phụ đề
   "Kiểm soát hoạt động tín dụng sau giải ngân", dropdown User 1/User 2/User 3,
   mặc định User 1, nút Đăng nhập; không có mật khẩu.
2. Ba User có vai trò `REPORT_VIEWER`; ánh xạ nội bộ User 1 → EMBED,
   User 2 → EXTERNAL, User 3 → LOCAL. Kiểm tra sessionStorage hợp lệ;
   chưa đăng nhập chuyển `/login`, đã đăng nhập truy cập `/login` chuyển `/reports`,
   truy cập trang quản trị trực tiếp chuyển `/reports`, đăng xuất xóa phiên.
3. Header `/reports`: tên hệ thống, tên User, vai trò Người xem báo cáo,
   nút đăng xuất. Không có menu quản trị hoặc dropdown đổi phương thức xem.
4. EMBED: URL cấu hình qua `VITE_POWERBI_EMBED_URL`, iframe Secure Embed,
   không dùng Publish to web; hiển thị trạng thái khi chưa cấu hình.
5. EXTERNAL: chỉ hiển thị liên kết/tệp được cấu hình qua
   `VITE_POWERBI_SERVICE_URL`, `VITE_POWERBI_PBIX_URL`,
   `VITE_POWERBI_PDF_URL`, `VITE_POWERBI_PPT_URL`.
6. LOCAL: dashboard trực tiếp dùng Chart.js, đọc `public/demo-data/report-data.json`
   hoặc `public/demo-data/report-data.csv`; 5 nhóm BC01–BC05.
   Không bịa số liệu; khi chưa có dữ liệu, hiển thị trạng thái chưa cấu hình.
7. Giao diện tiếng Việt, phong cách ngân hàng xanh dương/trắng/xám,
   responsive và ưu tiên diện tích dashboard.

## Không triển khai
- Không tiếp tục FIX-02–06.
- Không thay đổi PostgreSQL, schema, ETL hoặc dữ liệu.
- Không xóa mã nguồn cũ; route quản trị chỉ bị guard chuyển về `/reports`.
- Không commit .env, PBIX, database dump hoặc bí mật.

## Nghiệm thu
- `npm run build` phải thành công.
- Kiểm tra luồng login/logout/reload/direct URL cho cả ba User.
- Không cần backend hoặc PostgreSQL cho DEMO-001.
