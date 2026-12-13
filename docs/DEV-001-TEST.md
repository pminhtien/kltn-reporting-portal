# Kết quả kiểm thử DEV-001 — 12/12/2026

Trạng thái: bộ khung v0.1.0 đã được sinh, nghiệm thu thực tế chưa hoàn tất.

- Backend: `python -m pytest -q` — 14/14 PASS (fake connection); `python -m compileall -q app tests` — PASS. Python 3.13.5 trong môi trường kiểm tra, không phải Python 3.11.8 trên Windows của người dùng.
- Liveness: không gọi DB, HTTP 200. Readiness: HTTP 200/503; sai DB, thiếu schema/procedure/table, phiên không chỉ đọc, thiếu cấu hình/driver, lỗi kết nối/metadata đều có kiểm thử. Kiểm tra timeout/read-only của cấu hình engine; các thông báo lỗi giả có secret không xuất hiện trong response.
- Frontend: mã nguồn và cấu hình đã tạo; chưa biên dịch vì `npm install` thất bại với EAI_AGAIN tại registry.npmjs.org. Node 22.16.0, npm 10.9.2 trong môi trường kiểm tra. Chưa có lockfile, chưa chạy trình duyệt.
- Chưa kết nối PostgreSQL thật, chưa kiểm tra quyền database role hoặc thực thi driver Psycopg với máy chủ của người dùng. Không chạy ETL, không restore, không thay đổi DB.
- GitHub: repository đích chưa xuất hiện trong danh sách được cấp quyền; truy vấn trực tiếp trả 404. Chưa có commit/push. Không dùng repository public khác.
- Bộ khung được hiện thực lại theo SPEC-001; chưa có 21 file mã gốc Gemini để đối chiếu hoặc vá trực tiếp.

Bước nghiệm thu tiếp theo: cấp quyền repo private, commit bộ khung, Gemini code review, chạy pytest/npm build và kiểm thử localhost với kltn_sim như README. Không gửi file .env, mật khẩu hoặc bản dump lên GitHub/Drive.
