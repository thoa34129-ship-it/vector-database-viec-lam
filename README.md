# Nghiên cứu Vector Database và xây dựng ứng dụng việc làm

Ứng dụng Django của Nhóm 06 sử dụng PostgreSQL, pgvector và mô hình multilingual-e5-small. Các chức năng chính gồm tìm việc theo ngữ nghĩa, gợi ý việc từ CV, tìm ứng viên theo tin tuyển dụng, tìm tin tương tự và rà soát tin nghi trùng.

## Chạy trên máy cục bộ

1. Tạo môi trường Python và cài thư viện với `python -m pip install -r requirements.txt`.
2. Tạo cơ sở dữ liệu PostgreSQL tên `jobfinder` có hỗ trợ pgvector. Trên **cơ sở dữ liệu mới**, chạy `sql/01_create_tables.sql` để tạo các bảng nền. Tệp SQL có lệnh xóa bảng hiện có.
3. Đặt hai biến môi trường `JOBFINDER_DB_PASSWORD` (mật khẩu PostgreSQL) và `JOBFINDER_DJANGO_SECRET_KEY` (khóa Django riêng).
4. Tại thư mục `jobfinder_web`, chạy `python manage.py migrate` rồi `python manage.py runserver 127.0.0.1:8000`. Mở <http://127.0.0.1:8000>.

Với kho dữ liệu trống, có thể đăng tin trực tiếp trên web để tạo dữ liệu và embedding. Để nạp dữ liệu hàng loạt, đặt bộ dữ liệu đã được phép sử dụng vào `data/`, rồi dùng các script trong `src/` để chuẩn bị dữ liệu và tạo vector. Xem [hướng dẫn của dự án](jobfinder_web/HUONG_DAN_CHAY.md) để biết cấu trúc và các chức năng.

Sau khi có embedding, có thể tạo chỉ mục tìm kiếm với SQL sau.

```sql
CREATE INDEX IF NOT EXISTS jobs_embedding_hnsw ON jobs
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```
