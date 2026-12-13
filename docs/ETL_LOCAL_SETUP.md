# Thiết lập ETL local — branch_second

## Đã đối chiếu ngày 14/12/2026

Kết nối `kltn_sim` với transaction read-only: 24 bảng OLTP, 7 Dimension,
3 Fact; đủ 5 procedure SECURITY INVOKER với chữ ký đúng và 6 sequence
trong script. Đối chiếu metadata và các tham chiếu/thao tác trong procedure,
không chạy procedure, không dump, không đọc/in dữ liệu cá nhân.
Role `kltn_etl_executor` và hai bảng nhật ký chưa tồn tại.

Script [ETL_MVP_DATABASE.sql](./ETL_MVP_DATABASE.sql) giữ nguyên dữ liệu
nguồn/Data Mart, procedure, mật khẩu và ACL của các role khác/PUBLIC.
Quyền OLTP chỉ SELECT trên 17 bảng procedure/quality sử dụng; Dimension
SELECT/INSERT/UPDATE, Fact SELECT/INSERT/DELETE; sequence USAGE/SELECT.
Nhật ký có SELECT/INSERT/UPDATE/DELETE theo precondition hiện hành.
Không cấp superuser, ownership, CREATE schema, TRUNCATE hay quyền toàn schema.
Đây là quyền tối thiểu tương thích backend hiện tại, không phải mô hình RBAC mới.
Quyền PUBLIC có sẵn vẫn có hiệu lực; script không tuyên bố loại bỏ mọi quyền
gián tiếp của cluster. Role cũ có đặc quyền/membership sẽ bị chặn để DBA review.

## 1. Chạy thủ công bằng pgAdmin

1. Chọn đúng server local → Databases → **kltn_sim** → Query Tool bằng DBA
   có quyền tạo role, tạo bảng trong `etl` và GRANT các object liên quan.
   DBA có thể dùng tài khoản quản trị; **không dùng tài khoản đó làm ETL**.
2. Mở script trên, đọc rồi chạy **toàn bộ file**, không chọn từng đoạn.
   Script có BEGIN/COMMIT, timeout khóa 5 giây và kiểm tra đúng database.
   Thành công phải có COMMIT. Nếu lỗi, chạy `ROLLBACK;`, xử lý nguyên nhân
   rồi chạy lại toàn bộ. Không tự sửa bảng nguồn cho khớp script.
3. Script chạy lại không xóa/truncate dữ liệu hoặc reset mật khẩu.
   Bảng có sẵn được giữ nguyên, tên/thứ tự/kiểu cột khác sẽ bị chặn.
   IF NOT EXISTS không sửa constraint/index cũ; nếu bảng đã được tạo bằng
   script khác, DBA phải so cả NOT NULL, PK/FK, CHECK, DEFAULT và index
   với định nghĩa trong script trước khi dùng, không drop/recreate để thử.
4. Trong Login/Group Roles → `kltn_etl_executor` → Properties → Definition,
   đặt mật khẩu riêng mạnh, lưu cục bộ. Không gửi mật khẩu vào chat/Git.
5. Nếu DB_USER là role chỉ đọc riêng, DBA cấp USAGE schema `etl` và SELECT
   trên đúng hai bảng nhật ký cho role đó theo phần ghi chú trong script.
   Không đổi DB_USER sang role ETL; không tự thay quyền role đọc hiện tại.

## 2. Cấu hình backend/.env (người dùng tự thực hiện)

Giữ nguyên các biến DB_* đang hoạt động. Thêm/cập nhật các biến sau,
host/port phải trùng server local thực tế trong pgAdmin:

```dotenv
ETL_DB_HOST=127.0.0.1
ETL_DB_PORT=5432
ETL_DB_NAME=kltn_sim
ETL_DB_USER=kltn_etl_executor
ETL_DB_PASSWORD="MAT_KHAU_RIENG_DO_BAN_DAT"
```

Thay placeholder bằng mật khẩu thật, không dùng `postgres` cho ETL_DB_USER.
Nếu mật khẩu chứa dấu nháy/backslash, dùng cú pháp escape dotenv phù hợp.
Không commit file .env. Khởi động lại backend để nạp lại Settings/engine cache.
Lưu ý: startup hiện hành có reconcile nhật ký PENDING/RUNNING quá hạn;
hai bảng vừa tạo đang rỗng nên không có lịch sử cũ để cập nhật. Không tạo
nhật ký giả để thử. Nếu thiết lập lại trên DB có lịch sử, kiểm tra tác động
reconcile trước khi restart; không khởi động app để chẩn đoán thuần chỉ đọc.

## 3. Nghiệm thu sau khi thiết lập

Báo trong chat **“Đã thiết lập xong”**, không kèm secret. Agent kiểm tra trên
backend đang chạy (không khởi tạo TestClient lifespan với DB thật):

- GET `/api/v1/health/live`, GET `/api/v1/health/ready`.
- GET `/api/v1/etl/overview`: kết nối kltn_sim, không thiếu object/history;
  đếm thực tế 24/7/3/5, kỳ nguồn và kỳ Fact khớp SELECT chỉ đọc cùng thời điểm.
  Overview đếm metadata catalog nên không phải mở SELECT cả 24 bảng cho ETL.
- GET `/api/v1/etl/runs`: HTTP 200; nếu mới tạo nhật ký, `items=[]`, `total=0`
  là đúng, không tạo lịch sử hồi tố từ Fact đã có.
- POST `/api/v1/etl/validate` với `{"run_type":"ALL_DATA"}`: kiểm tra
  `valid`, từng check và `missing_conditions`, không chỉ HTTP 200.
  Endpoint này chỉ kiểm tra điều kiện và thử/nhả advisory lock, không CALL
  procedure hoặc ghi nhật ký; khác với quality validation sau ETL.
- Đăng nhập User 4 → ETL: đối chiếu từng số/kỳ với API và SQL chỉ đọc;
  lịch sử rỗng không đồng nghĩa Data Mart chưa có dữ liệu. Kiểm tra lỗi
  không còn và không biến dữ liệu chưa tải thành số 0.

**Không POST `/api/v1/etl/runs`, không bấm Chạy ETL/nạp lại** khi chưa có
xác nhận riêng. Validate thành công không chứng minh procedure đã chạy đúng.
API live và UI với role mới hiện vẫn chờ người dùng thiết lập, chưa nghiệm thu.
