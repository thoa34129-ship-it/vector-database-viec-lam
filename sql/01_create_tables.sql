-- =====================================================================
-- JobFinder - Bước 3: Tạo bảng
-- Chạy trong pgAdmin, Query Tool của database "jobfinder"
-- =====================================================================

-- Bật pgvector (nếu đã bật rồi thì lệnh này không làm gì)
CREATE EXTENSION IF NOT EXISTS vector;

-- ---------------------------------------------------------------------
-- Bảng 1: jobs - tin tuyển dụng (lấy từ VietJobs)
-- Dữ liệu thường: tiêu đề, địa điểm, lương... dùng để lọc bằng SQL
-- Cột vector: embedding - đại diện cho ý nghĩa của tin, dùng để tìm gần nghĩa
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS jobs;
CREATE TABLE jobs (
    job_id              INTEGER PRIMARY KEY,
    job_title           TEXT NOT NULL,
    location            TEXT,
    category            TEXT,
    experience_required TEXT,
    contract_type       TEXT,
    salary              TEXT,
    salary_min          NUMERIC,      -- đơn vị: triệu đồng
    salary_max          NUMERIC,
    salary_avg          NUMERIC,
    qualifications      TEXT,
    technical_skills    TEXT,
    soft_skills         TEXT,
    benefits            TEXT,
    description         TEXT NOT NULL,
    requirements_text   TEXT,
    embedding           vector(384)   -- sẽ điền ở bước tạo embedding
);

-- ---------------------------------------------------------------------
-- Bảng 2: candidates - hồ sơ (CV) ứng viên giả lập
-- category dùng làm "đáp án" để kiểm tra kết quả tìm kiếm có đúng ngành không
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS candidates;
CREATE TABLE candidates (
    candidate_id     SERIAL PRIMARY KEY,
    full_name        TEXT NOT NULL,
    desired_title    TEXT,
    category         TEXT,
    location         TEXT,
    experience_years INTEGER,
    expected_salary  NUMERIC,         -- đơn vị: triệu đồng
    skills           TEXT,
    cv_text          TEXT NOT NULL,   -- nội dung CV, dùng để tạo embedding
    embedding        vector(384)
);

-- Kiểm tra: phải thấy 2 bảng jobs và candidates
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
