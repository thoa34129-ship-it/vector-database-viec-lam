"""
Bước 5 - Sinh CV giả lập và nạp vào bảng candidates.

Mỗi CV được sinh dựa trên một tin tuyển dụng thật cùng ngành (lấy kỹ năng, kinh nghiệm,
mức lương, học vấn), rồi thêm nhiễu ngẫu nhiên để CV không giống hệt tin gốc.
Cột category của CV là "đáp án" dùng để kiểm tra kết quả tìm kiếm ở bước đánh giá.

Chạy (từ thư mục JobFinder):  python src/generate_candidates.py
Chạy lại nhiều lần vẫn an toàn: bảng candidates được làm rỗng trước khi nạp.
"""
import ast
import random
import re
from pathlib import Path

import pandas as pd

from db import get_connection

# ---------- Cấu hình ----------
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "data" / "jobs_clean.csv"
N_CANDIDATES = 1000     # tổng số CV
MIN_PER_CAT = 20        # mỗi ngành có ít nhất bấy nhiêu CV
SEED = 42               # cố định để lần nào chạy cũng ra cùng bộ CV

random.seed(SEED)

# ---------- Danh sách họ tên ----------
HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ",
      "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý"]
DEM_NAM = ["Văn", "Minh", "Quang", "Đức", "Hữu", "Gia", "Thanh", "Anh", "Hoàng", "Tuấn"]
TEN_NAM = ["Anh", "Bình", "Dũng", "Hải", "Hiếu", "Hùng", "Huy", "Khang", "Long", "Nam",
           "Phong", "Quân", "Sơn", "Trung", "Tuấn", "Việt", "Đạt", "Thịnh", "Khoa", "Tâm"]
DEM_NU = ["Thị", "Ngọc", "Thanh", "Phương", "Minh", "Bảo", "Kim", "Thu", "Mỹ", "Hồng"]
TEN_NU = ["Anh", "Châu", "Hà", "Hoa", "Lan", "Linh", "Mai", "Ngân", "Nhung", "Phương",
          "Quỳnh", "Thảo", "Trang", "Vy", "Yến", "Hương", "Trâm", "Uyên", "My", "Ly"]


def random_name():
    if random.random() < 0.5:
        return f"{random.choice(HO)} {random.choice(DEM_NAM)} {random.choice(TEN_NAM)}"
    return f"{random.choice(HO)} {random.choice(DEM_NU)} {random.choice(TEN_NU)}"


def parse_list(value):
    """Cột dạng "['a', 'b']" (chuỗi) -> list Python. Thiếu dữ liệu -> list rỗng."""
    if not isinstance(value, str) or not value.strip():
        return []
    try:
        result = ast.literal_eval(value)
        return [str(x).strip() for x in result if str(x).strip()]
    except (ValueError, SyntaxError):
        return []


def parse_experience(value):
    """'2 năm' -> 2, 'Không yêu cầu' -> 0."""
    m = re.search(r"\d+", value) if isinstance(value, str) else None
    return int(m.group()) if m else 0


# ---------- 1. Đọc tin tuyển dụng ----------
jobs = pd.read_csv(INPUT_FILE, dtype=str, encoding="utf-8-sig")
for col in ["salary_min", "salary_max"]:
    jobs[col] = pd.to_numeric(jobs[col], errors="coerce")
jobs = jobs.dropna(subset=["salary_min", "salary_max"])
jobs["tech_list"] = jobs["technical_skills"].apply(parse_list)
jobs["soft_list"] = jobs["soft_skills"].apply(parse_list)
jobs["qual_list"] = jobs["qualifications"].apply(parse_list)
print(f"Đọc {len(jobs)} tin tuyển dụng, {jobs['category'].nunique()} ngành")

# kho kỹ năng chuyên môn và kỹ năng mềm của từng ngành (để thêm nhiễu)
tech_pool = {c: sorted({s for lst in g["tech_list"] for s in lst}) for c, g in jobs.groupby("category")}
soft_pool = {c: sorted({s for lst in g["soft_list"] for s in lst}) for c, g in jobs.groupby("category")}
top_locations = (
    jobs["location"].str.split(",").str[0].str.strip().value_counts().head(12).index.tolist()
)

# ---------- 2. Chia số CV cho từng ngành ----------
# dùng căn bậc hai của số tin để ngành nhỏ vẫn có đủ CV
counts = jobs["category"].value_counts()
weights = counts ** 0.5
n_per = (weights / weights.sum() * N_CANDIDATES).round().astype(int).clip(lower=MIN_PER_CAT)
diff = N_CANDIDATES - int(n_per.sum())
order = list(counts.index)
i = 0
while diff != 0:
    cat = order[i % len(order)]
    step = 1 if diff > 0 else -1
    if n_per[cat] + step >= MIN_PER_CAT:
        n_per[cat] += step
        diff -= step
    i += 1

# ---------- 3. Sinh CV ----------
GENERIC_EDU = ["Tốt nghiệp Trung cấp", "Tốt nghiệp Cao đẳng", "Tốt nghiệp Đại học"]


def make_cv_text(name, title, loc, exp_years, edu, skills, soft, salary):
    if exp_years == 0:
        exp_text = "chưa có kinh nghiệm, sẵn sàng học hỏi"
    else:
        exp_text = f"{exp_years} năm kinh nghiệm ở vị trí {title.lower()}"
    skills_text = ", ".join(skills) if skills else "học hỏi nhanh, thích nghi tốt"
    soft_text = ", ".join(soft) if soft else "chăm chỉ, có trách nhiệm"

    template = random.choice(["A", "B", "C"])
    if template == "A":
        return (f"{name} - ứng viên vị trí {title}. Mục tiêu nghề nghiệp: tìm công việc {title} "
                f"tại {loc}. Kinh nghiệm: {exp_text}. Học vấn: {edu}. Kỹ năng chuyên môn: "
                f"{skills_text}. Điểm mạnh: {soft_text}. Mức lương mong muốn: khoảng "
                f"{salary:g} triệu đồng/tháng.")
    if template == "B":
        intro = (f"Tôi là {name}, chưa có kinh nghiệm, sẵn sàng học hỏi." if exp_years == 0
                 else f"Tôi là {name}, có {exp_text}.")
        soft_lower = ", ".join(x[0].lower() + x[1:] for x in soft) if soft else soft_text
        return (f"{intro} Tôi mong muốn ứng tuyển vị trí {title} tại {loc}. "
                f"Học vấn: {edu}. Tôi có các kỹ năng: {skills_text}. Bản thân là người {soft_lower}. "
                f"Lương mong muốn từ {salary:g} triệu đồng/tháng.")
    return (f"HỒ SƠ ỨNG VIÊN\nHọ tên: {name}\nVị trí mong muốn: {title}\nNơi làm việc: {loc}\n"
            f"Kinh nghiệm: {exp_text}\nHọc vấn: {edu}\nKỹ năng: {skills_text}\n"
            f"Điểm mạnh: {soft_text}\nLương mong muốn: {salary:g} triệu đồng/tháng")


rows = []
for category, n in n_per.items():
    group = jobs[jobs["category"] == category]
    for _ in range(int(n)):
        job = group.sample(n=1, random_state=random.randint(0, 10**9)).iloc[0]

        title = job["job_title"]
        loc = job["location"].split(",")[0].strip() if random.random() < 0.7 else random.choice(top_locations)

        base_exp = parse_experience(job["experience_required"])
        exp_years = random.randint(0, 2) if base_exp == 0 else max(0, base_exp + random.choice([-1, 0, 0, 1, 2]))

        # kỹ năng chuyên môn: lấy một phần từ tin gốc, thêm vài kỹ năng cùng ngành làm nhiễu
        own = job["tech_list"]
        skills = random.sample(own, k=max(1, round(len(own) * random.uniform(0.6, 1.0)))) if own else []
        extra_pool = [s for s in tech_pool.get(category, []) if s not in skills]
        if extra_pool:
            skills += random.sample(extra_pool, k=min(len(extra_pool), random.randint(1, 3)))
        random.shuffle(skills)

        soft_src = job["soft_list"] or soft_pool.get(category, [])
        soft = random.sample(soft_src, k=min(len(soft_src), random.randint(2, 3))) if soft_src else []

        quals = [q for q in job["qual_list"] if len(q) <= 120]
        edu = random.choice(quals) if quals else random.choice(GENERIC_EDU)

        low, high = float(job["salary_min"]), float(job["salary_max"])
        salary = round(random.uniform(low, high) * 2) / 2     # làm tròn tới 0.5 triệu

        name = random_name()
        loc = loc.title()      # "hồ chí minh" -> "Hồ Chí Minh"
        cv_text = make_cv_text(name, title, loc, exp_years, edu, skills, soft, salary)
        rows.append((name, title, category, loc, exp_years, salary, ", ".join(skills), cv_text))

random.shuffle(rows)
print(f"Đã sinh {len(rows)} CV")

# ---------- 4. Nạp vào PostgreSQL ----------
with get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("TRUNCATE TABLE candidates RESTART IDENTITY")
        with cur.copy(
            "COPY candidates (full_name, desired_title, category, location, "
            "experience_years, expected_salary, skills, cv_text) FROM STDIN"
        ) as copy:
            for row in rows:
                copy.write_row(row)
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
    print(f"\nĐã nạp {total} CV vào bảng candidates")
    print("\nSố CV theo ngành:")
    for category, n in conn.execute(
        "SELECT category, COUNT(*) FROM candidates GROUP BY category ORDER BY COUNT(*) DESC"
    ):
        print(f"  {n:5d}  {category}")

    print("\n2 CV mẫu:")
    for candidate_id, text in conn.execute(
        "SELECT candidate_id, cv_text FROM candidates ORDER BY candidate_id LIMIT 2"
    ):
        print(f"\n--- CV #{candidate_id} ---\n{text}")
