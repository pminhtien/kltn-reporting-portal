# Kiểm thử và bàn giao
Chạy từ workspace Windows PowerShell, không in bí mật hoặc nội dung .env. Kiểm tra git status trước. Không tự cài/nâng cấp dependency nếu môi trường đã có.

Backend (từ root):
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```
Frontend (từ root):
```powershell
cd frontend
npm run build
```
Kiểm tra Problems/Pylance; nếu có công cụ typecheck đã cài thì chạy, không tự tải dependency mới. Với HTTPException.detail, kiểm tra isinstance(detail, dict) trước khi cast nếu cần để Pylance hiểu; không tắt kiểm tra kiểu. Test không được kết nối DB thật; dependency override và mock Session/DBAPI. Test regression không bỏ baseline. Cảnh báo Starlette/httpx ghi nhận, chưa tự đổi dependency.

Kiểm thử tích hợp read-only localhost chỉ khi chủ dự án cho phép: health live/ready, source API sau khi có service thật, UI 8 nhóm, filters, pagination, lỗi và liên kết chéo. Không thay DB_NAME, xóa schema, restore hay chạy ETL để thử. Đối chiếu số liệu theo cùng grain/T; không dùng mock để tuyên bố số liệu đúng.

Bàn giao ngắn: mã nhiệm vụ, file thay đổi, lý do, kết quả command (pass/fail/skipped/warnings), vấn đề chưa kiểm, git diff --stat và điểm cần review. Không tự commit/push/merge. Dừng tại tiêu chí nhiệm vụ.
