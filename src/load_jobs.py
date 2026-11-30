"""
Bước 4 - Nạp tin tuyển dụng từ data/jobs_clean.csv vào bảng jobs.
(Chưa có vector, cột embedding để trống, sẽ điền ở bước sau.)

Chạy (từ thư mục JobFinder):  python src/load_jobs.py
Chạy lại nhiều lần vẫn an toàn: bảng jobs được làm rỗng trước khi nạp.
"""
from pathlib import Path

import pandas as pd

from db import get_connection

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "data" / "jobs_clean.csv"

TEXT_COLS = [
    "job_title", "location", "category", "experience_required", "contract_type",
    "salary", "qualifications", "technical_skills", "soft_skills", "benefits",
    "description", "requirements_text",
]
NUM_COLS = ["salary_min", "salary_max", "salary_avg"]
# thứ tự cột phải khớp với câu lệnh COPY bên dưới
COLUMNS = ["job_id"] + TEXT_COLS[:6] + NUM_COLS + TEXT_COLS[6:]

# ---------- 1. Đọc file ----------
df = pd.read_csv(INPUT_FILE, dtype=str, encoding="utf-8-sig")
print(f"Đọc được {len(df)} dòng từ {INPUT_FILE.name}")

# ---------- 2. Chuẩn bị kiểu dữ liệu ----------
df["job_id"] = df["job_id"].astype(int)
for col in NUM_COLS:
    df[col] = pd.to_numeric(df[col], errors="coerce")
for col in TEXT_COLS:
    # PostgreSQL không chấp nhận ký tự NUL (\x00) trong chuỗi
    df[col] = df[col].str.replace("\x00", "", regex=False)

# NaN -> None để lưu thành NULL trong database
df = df[COLUMNS].astype(object).where(df[COLUMNS].notna(), None)

# ---------- 3. Nạp vào PostgreSQL bằng COPY (nhanh) ----------
with get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("TRUNCATE TABLE jobs")
        with cur.copy(f"COPY jobs ({', '.join(COLUMNS)}) FROM STDIN") as copy:
            for row in df.itertuples(index=False, name=None):
                copy.write_row(row)
    conn.commit()

    # ---------- 4. Kiểm tra ----------
    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    print(f"\nĐã nạp {total} tin vào bảng jobs")

    print("\nSố tin theo ngành:")
    for category, n in conn.execute(
        "SELECT category, COUNT(*) FROM jobs GROUP BY category ORDER BY COUNT(*) DESC"
    ):
        print(f"  {n:6d}  {category}")

    print("\n3 tin mẫu:")
    for job_id, title, location, salary_min, salary_max in conn.execute(
        "SELECT job_id, job_title, location, salary_min, salary_max "
        "FROM jobs ORDER BY job_id LIMIT 3"
    ):
        print(f"  #{job_id} | {title} | {location} | lương {salary_min}-{salary_max} triệu")
