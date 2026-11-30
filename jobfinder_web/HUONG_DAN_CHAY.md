# Hướng dẫn Chạy Website Tuyển dụng JobFinder (Django + Vector Database)

Dự án JobFinder đã được nâng cấp hoàn chỉnh từ Streamlit sang giao diện Web chuyên nghiệp sử dụng **Python Django**, **Tailwind CSS**, cơ sở dữ liệu **PostgreSQL** kết hợp tiện ích mở rộng **pgvector** và mô hình AI **intfloat/multilingual-e5-small**.

---

## 1. Kiến trúc hệ thống và Công nghệ

- **Backend**: Python Django 6.x
- **Frontend**: HTML5, JavaScript, **Tailwind CSS** (responsive trên mọi thiết bị)
- **Database**: PostgreSQL (kết nối database `jobfinder` hiện tại)
- **Vector Database**: pgvector với chỉ mục HNSW (`jobs_embedding_hnsw`)
- **Embedding Model**: `intfloat/multilingual-e5-small`
  - Kích thước vector: 384 chiều
  - Độ đo tương đồng: Cosine Distance (toán tử `<=>`)
  - Quy tắc tiền tố E5:
    - `query: ` cho câu hỏi tìm kiếm, nội dung CV khi đi tìm việc, hoặc tin tuyển dụng khi tìm ứng viên.
    - `passage: ` cho dữ liệu văn bản lưu vào cơ sở dữ liệu (tin tuyển dụng mới, CV mới).
- **Trích xuất CV**: Hỗ trợ trực tiếp 2 định dạng phổ biến nhất là **PDF** (bằng PyMuPDF) và **DOCX** (bằng python-docx).

---

## 2. Cấu trúc thư mục dự án

```
D:\JobFinder/
├── jobfinder_web/                # Django Web Project mới
│   ├── manage.py
│   ├── config/                   # Cấu hình chính (settings, urls, wsgi)
│   ├── accounts/                 # Quản lý tài khoản và hồ sơ người dùng
│   ├── jobs/                     # Quản lý tin tuyển dụng, lưu việc làm
│   ├── cvs/                      # Quản lý tải lên, trích xuất CV và gợi ý việc làm
│   ├── core/                     # Tầng nghiệp vụ xử lý AI & Vector Search
│   │   ├── embedding.py          # Singleton model E5, encode passage/query
│   │   ├── services.py           # 5 chức năng Vector Database cốt lõi
│   │   └── cv_parser.py          # Trích xuất và chuẩn hóa thông tin CV
│   ├── templates/                # Giao diện HTML với Tailwind CSS
│   │   ├── base.html             # Layout chung, navbar, messages, footer
│   │   ├── home.html             # Trang chủ (phân chia rõ 2 nhóm Người tìm việc & NTD)
│   │   ├── accounts/             # Đăng nhập, đăng ký, hồ sơ
│   │   ├── jobs/                 # Tìm việc, chi tiết, đăng tin, sửa tin, việc tương tự...
│   │   └── cvs/                  # Tải CV, xem lại & xác nhận, quản lý CV cá nhân
│   ├── static/                   # Static files
│   └── media/                    # Nơi lưu trữ file CV upload an toàn
├── src/                          # Giữ nguyên toàn bộ mã nguồn ban đầu
├── data/                         # Dữ liệu gốc và file clean CSV (giữ nguyên)
├── results/                      # Báo cáo thí nghiệm và Benchmark (giữ nguyên)
├── sql/                          # Script SQL khởi tạo ban đầu (giữ nguyên)
├── app.py                        # Giao diện Streamlit cũ (vẫn có thể chạy độc lập)
└── test_all_features.py          # Script kiểm thử tự động 100% chức năng
```

---

## 3. Hệ thống tài khoản người dùng

Hệ thống **không chia tài khoản thành hai loại cố định**. Một người dùng sau khi đăng ký có thể sử dụng đồng thời cả 2 vai trò:

### Vai trò Người ứng tuyển:
1. **Tìm kiếm việc làm (Semantic Job Search)**: Tìm theo ngôn ngữ tự nhiên.
2. **Tải lên & Quản lý CV**: Hỗ trợ PDF, DOCX, tự động bóc tách các mục kỹ năng, học vấn, kinh nghiệm, cho phép người dùng rà soát và lưu vector.
3. **Gợi ý việc làm từ CV (Job Recommendation)**: So sánh trực tiếp vector CV với hơn 35.000 tin tuyển dụng.
4. **Tìm công việc tương tự**: Khám phá các cơ hội nghề nghiệp liên quan.
5. **Lưu công việc yêu thích**: Đánh dấu các tin để theo dõi sau.
6. **Kiểm soát quyền riêng tư CV**: Tùy chọn cho phép hoặc không cho phép nhà tuyển dụng tìm thấy hồ sơ của mình.

### Vai trò Nhà tuyển dụng:
1. **Đăng tin tuyển dụng mới**: Biểu mẫu chuyên nghiệp, đầy đủ các trường (chức danh, mức lương, kinh nghiệm, kỹ năng, mô tả, quyền lợi). Hệ thống tự động tổng hợp văn bản và chuyển đổi thành Vector E5 lưu vào pgvector.
2. **Quản lý tin đã đăng**: Xem, chỉnh sửa (tự động cập nhật lại vector) hoặc xóa tin do mình sở hữu.
3. **Tìm kiếm ứng viên (Candidate Search)**: Lấy tin tuyển dụng làm vector truy vấn để tìm các hồ sơ CV phù hợp nhất từ kho ứng viên và các CV công khai của người dùng thật.
4. **Phát hiện tin trùng lặp (Duplicate Detection)**: Rà soát các tin có khoảng cách Cosine nhỏ hơn ngưỡng (0.02, 0.05...) để phát hiện tin trùng hoặc đăng lại.

---

## 4. Cách khởi chạy Website

### Bước 1: Kích hoạt môi trường ảo (Virtual Environment)
Mở PowerShell tại thư mục `D:\JobFinder`:
```powershell
.\venv\Scripts\Activate.ps1
```

### Bước 2: Chạy Server Django
Chuyển vào thư mục `jobfinder_web` và chạy server:
```powershell
cd D:\JobFinder\jobfinder_web
python manage.py runserver 127.0.0.1:8000
```

### Bước 3: Truy cập vào trình duyệt
Mở trình duyệt web và truy cập địa chỉ:
👉 **http://127.0.0.1:8000**

---

## 5. Chạy kiểm thử tự động (Verification Test)

Để kiểm tra nhanh tính toàn vẹn của cả 5 chức năng Vector Database và các tính năng mới:
```powershell
cd D:\JobFinder\jobfinder_web
python test_all_features.py
```
Script sẽ tự động chạy qua 10 kịch bản kiểm thử:
1. Kiểm tra tải trang chủ
2. Semantic Job Search
3. Job Recommendation từ CV
4. Candidate Search cho tin tuyển dụng
5. Similar Job Search
6. Duplicate Job Detection
7. Đăng ký & Đăng nhập tài khoản
8. Đăng tin tuyển dụng & tạo vector E5
9. Lưu công việc yêu thích
10. Trích xuất văn bản từ CV & chuẩn hóa dữ liệu
