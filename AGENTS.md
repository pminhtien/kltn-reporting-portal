# Hướng dẫn coding agent

## Bắt đầu
- Đọc `docs/CURRENT_TASK.md` để xác định phạm vi; `docs/PROJECT_CONTEXT.md` cho kiến trúc; `docs/BUSINESS_RULES.md` cho nghiệp vụ; `docs/OLTP_SCHEMA_REFERENCE.md` cho cấu trúc nguồn; `docs/TESTING_GUIDE.md` cho nghiệm thu.
- Kiểm tra git status và branch, đọc file thật. Không reset, stash, checkout đè hoặc xóa thay đổi của người dùng.
- Mỗi lượt: nêu kế hoạch ngắn, sửa trực tiếp file cần thiết, chạy kiểm thử khả thi, đọc diff, báo kết quả rồi dừng.
- Chủ dự án quyết định phạm vi và merge. ChatGPT review nghiệp vụ/kiến trúc; Copilot thực hiện code/test; Gemini chỉ phản biện khi cần. Không cần chuyển toàn bộ code qua chat.

## Giới hạn bắt buộc
- Chỉ dữ liệu mô phỏng kltn_sim; không ghi DB/ETL/DDL/DML, không chạy dump, không sửa role hoặc kết nối thật để test lỗi. Giữ health live/ready và FIX-01.
- PostgreSQL read-only không thay thế quyền DB tối thiểu. SQL tham số hóa; sort allow-list; không nhận SQL từ client; không log exception thô, DSN, mật khẩu, dữ liệu cá nhân.
- Repository public: chỉ code và đặc tả kỹ thuật đã rà soát; không commit .env, full SQL, backup, PBIX, hồ sơ, tài liệu riêng. DDL gốc chỉ dùng cục bộ nếu cần; reference trong docs là bản tóm lược, không phải migration.
- Không tự đổi framework, dependency, API prefix, CORS, port, schema hoặc nghiệp vụ. Không tự mở nhiệm vụ tiếp theo. Không tự push hoặc merge main.
- Python type hints rõ; tránh Any/type: ignore để che lỗi. TS strict, Decimal JSON string, nullable khớp DDL. Comment cho logic phức tạp.
- Không tuyên bố PASS nếu chưa chạy; phân biệt mock, static check, integration thật. Báo command, exit/result, số test và blocker.

## Nguồn và ưu tiên
Mã workspace quyết định tích hợp. DDL gốc kltn_sim_schema.sql quyết định cột, kiểu, constraint; bản reference chỉ hỗ trợ. Quyết định đã duyệt và quy tắc nghiệp vụ quyết định phạm vi. Khi mâu thuẫn với bản thiết kế cũ hoặc bản AI, không tự sửa CSDL để khớp code.
