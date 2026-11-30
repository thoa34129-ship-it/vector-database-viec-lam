"""
Chạy thử 5 chức năng tìm kiếm trên dòng lệnh.
Chạy (từ thư mục JobFinder):  python src/demo_search.py
"""
import time

import search


def show_jobs(rows, limit=5):
    for r in rows[:limit]:
        salary = f"{r['salary_min']:g}-{r['salary_max']:g} triệu" if r["salary_min"] is not None else "?"
        print(f"  #{r['job_id']:<6} {r['distance']:.4f} | {r['job_title']} | {r['location']} | {salary}")
    if not rows:
        print("  (không có kết quả)")


def timed(label, func, *args, **kwargs):
    t0 = time.perf_counter()
    result = func(*args, **kwargs)
    print(f"\n{label}   [{(time.perf_counter() - t0) * 1000:.0f} ms]")
    return result


print("Đang tải mô hình...")
search.get_model()
conn = search.connect()

# --- 1. Tìm việc bằng câu mô tả ---
query = "kế toán tổng hợp, thành thạo Excel và lập báo cáo thuế"
show_jobs(timed(f"1. Tìm việc: \"{query}\"", search.search_jobs_by_text, conn, query))
show_jobs(timed("   ...kèm điều kiện: tại Hà Nội, lương thấp nhất từ 10 triệu",
                search.search_jobs_by_text, conn, query, location="hà nội", min_salary=10))

# --- 2. Tìm việc phù hợp với CV ---
cv_id, cv_name, cv_title, cv_text = conn.execute(
    "SELECT candidate_id, full_name, desired_title, cv_text FROM candidates ORDER BY candidate_id LIMIT 1"
).fetchone()
print(f"\nCV số {cv_id} ({cv_name}), vị trí mong muốn: {cv_title}")
print(f"  Nội dung: {cv_text[:300].replace(chr(10), ' ')}...")
show_jobs(timed("2. Tìm việc phù hợp với CV này", search.match_jobs_for_cv, conn, cv_text))

# --- 3. Tìm ứng viên cho một tin ---
job_id, job_title = conn.execute("SELECT job_id, job_title FROM jobs ORDER BY job_id LIMIT 1").fetchone()
print(f"\nTin số {job_id}: {job_title}")
candidates = timed("3. Tìm ứng viên phù hợp với tin này", search.find_candidates_for_job, conn, job_id)
for c in candidates[:5]:
    print(f"  CV #{c['candidate_id']:<5} {c['distance']:.4f} | {c['full_name']} | {c['desired_title']} | "
          f"{c['experience_years']} năm | {c['location']}")

# --- 4. Tìm tin tương tự ---
show_jobs(timed(f"4. Các tin tương tự tin số {job_id}", search.find_similar_jobs, conn, job_id))

# --- 5. Phát hiện tin trùng ---
dups = timed(f"5. Tin trùng hoặc gần trùng với tin số {job_id} (khoảng cách <= {search.DUPLICATE_THRESHOLD})",
             search.find_duplicate_jobs, conn, job_id)
show_jobs(dups, limit=10)
