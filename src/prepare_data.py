"""
Bước 1 - Chuẩn bị dữ liệu:
đọc VietJobs.csv, kiểm tra chất lượng, làm sạch và lưu ra file sạch.

SAMPLE_SIZE = None  -> lấy TOÀN BỘ tin sau khi làm sạch (file jobs_clean.csv)
SAMPLE_SIZE = 500   -> chỉ lấy mẫu 500 tin để thử nhanh (file jobs_500.csv)

Chạy (từ thư mục JobFinder):  python src/prepare_data.py
"""
import math
from pathlib import Path

import pandas as pd

# ---------- Cấu hình ----------
BASE_DIR = Path(__file__).resolve().parent.parent   # thư mục JobFinder
INPUT_FILE = BASE_DIR / "data" / "VietJobs.csv"
SAMPLE_SIZE = None      # None = lấy toàn bộ; hoặc một số, ví dụ 500
MIN_DESC_LEN = 150      # bỏ các tin có mô tả quá ngắn
RANDOM_STATE = 42       # để lần chạy nào cũng ra cùng kết quả

out_name = "jobs_clean.csv" if SAMPLE_SIZE is None else f"jobs_{SAMPLE_SIZE}.csv"
OUTPUT_FILE = BASE_DIR / "data" / out_name

# ---------- 1. Đọc dữ liệu ----------
df = pd.read_csv(INPUT_FILE, dtype=str, encoding="utf-8")
print("=== 1. ĐỌC DỮ LIỆU ===")
print("Số dòng, số cột:", df.shape)
print("Các cột:", list(df.columns))

# ---------- 2. Kiểm tra chất lượng ----------
print("\n=== 2. KIỂM TRA ===")
print("Số ô thiếu theo từng cột:")
print(df.isna().sum().to_string())
dup = df.duplicated(subset=["job_title", "description"]).sum()
print(f"\nSố tin trùng (cùng tiêu đề và mô tả): {dup}")
print("\nSố tin theo ngành (category):")
print(df["category"].value_counts().to_string())

# ---------- 3. Làm sạch ----------
print("\n=== 3. LÀM SẠCH ===")
n_before = len(df)

# bỏ khoảng trắng thừa ở các cột chữ
for col in df.columns:
    df[col] = df[col].str.strip()

# bỏ tin thiếu tiêu đề, mô tả hoặc ngành
df = df.dropna(subset=["job_title", "description", "category"])
# bỏ tin trùng
df = df.drop_duplicates(subset=["job_title", "description"])
# bỏ tin có mô tả quá ngắn
df = df[df["description"].str.len() >= MIN_DESC_LEN]

# chuyển các cột lương sang số (salary_avg có dạng "18 triệu" nên phải tách lấy phần số)
for col in ["salary_min", "salary_max"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
df["salary_avg"] = pd.to_numeric(
    df["salary_avg"].str.extract(r"(\d+(?:[.,]\d+)?)")[0].str.replace(",", ".", regex=False),
    errors="coerce",
)

print(f"Trước: {n_before} tin  ->  Sau làm sạch: {len(df)} tin")

# ---------- 4. Chọn dữ liệu ----------
print("\n=== 4. CHỌN DỮ LIỆU ===")
if SAMPLE_SIZE is None:
    sample = df.sample(frac=1, random_state=RANDOM_STATE)   # giữ toàn bộ, xáo trộn thứ tự
    print(f"Giữ toàn bộ {len(sample)} tin")
else:
    n_cat = df["category"].nunique()
    per_cat = math.ceil(SAMPLE_SIZE / n_cat)
    parts = [
        g.sample(n=min(per_cat, len(g)), random_state=RANDOM_STATE)
        for _, g in df.groupby("category")
    ]
    sample = pd.concat(parts)
    # nếu chưa đủ thì bù thêm ngẫu nhiên từ phần còn lại
    if len(sample) < SAMPLE_SIZE:
        rest = df.drop(sample.index)
        need = min(SAMPLE_SIZE - len(sample), len(rest))
        sample = pd.concat([sample, rest.sample(n=need, random_state=RANDOM_STATE)])
    sample = sample.sample(n=min(SAMPLE_SIZE, len(sample)), random_state=RANDOM_STATE)
    print(f"Lấy mẫu {len(sample)} tin, tối đa {per_cat} tin/ngành")

sample = sample.reset_index(drop=True)
sample.insert(0, "job_id", sample.index + 1)

print("Phân bố theo ngành:")
print(sample["category"].value_counts().to_string())
print("\n10 địa điểm xuất hiện nhiều nhất:")
print(sample["location"].value_counts().head(10).to_string())

# ---------- 5. Lưu kết quả ----------
sample.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")
print(f"\nĐã lưu {len(sample)} tin vào: {OUTPUT_FILE}")
