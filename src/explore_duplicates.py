"""
Xem phân bố khoảng cách giữa mỗi tin và tin gần nhất của nó, để chọn ngưỡng "tin trùng".
Kết quả in ra màn hình và lưu vào results/duplicate_threshold.md.

Chạy (từ thư mục JobFinder):  python src/explore_duplicates.py
Sau đó đặt DUPLICATE_THRESHOLD trong search.py theo kết quả.
"""
from pathlib import Path

import numpy as np

import search

N_SAMPLE = 3000                    # số tin lấy mẫu (job_id nhỏ nhất, thứ tự đã xáo ngẫu nhiên)
BINS = [0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.2, 1.0]
EXAMPLES_PER_RANGE = 2
RESULT_DIR = Path(__file__).resolve().parent.parent / "results"

conn = search.connect()
ids = [r[0] for r in conn.execute(
    "SELECT job_id FROM jobs WHERE job_id <= %s ORDER BY job_id", (N_SAMPLE,)).fetchall()]
print(f"Đang tìm tin gần nhất cho {len(ids)} tin...")

pairs = []     # (khoảng cách, job_id, job_id của tin gần nhất)
for job_id in ids:
    nearest = search.find_similar_jobs(conn, job_id, k=1)
    if nearest:
        pairs.append((nearest[0]["distance"], job_id, nearest[0]["job_id"]))
dist = np.array([p[0] for p in pairs])

md = ["# Chọn ngưỡng phát hiện tin trùng", "",
      f"Mẫu {len(pairs)} tin. Với mỗi tin, tìm tin khác gần nhất và ghi lại khoảng cách cosine.", "",
      "## 1. Phân bố khoảng cách tới tin gần nhất", "",
      "| Khoảng cách | Số tin | Tỉ lệ |", "|---|---|---|"]
counts, _ = np.histogram(dist, bins=BINS)
for lo, hi, n in zip(BINS[:-1], BINS[1:], counts):
    md.append(f"| {lo:g} đến {hi:g} | {n} | {100 * n / len(dist):.1f}% |")
md += ["", "Phân vị: " + ", ".join(f"{p}% = {np.percentile(dist, p):.4f}" for p in (1, 5, 25, 50, 75, 95)), "",
       "## 2. Ví dụ các cặp tin theo khoảng cách", "",
       "Đọc các cặp để xem từ khoảng cách nào trở đi thì hai tin không còn là cùng một công việc.", ""]

for lo, hi in zip(BINS[:-1], BINS[1:]):
    group = [p for p in pairs if lo <= p[0] < hi][:EXAMPLES_PER_RANGE]
    if not group:
        continue
    md.append(f"### Khoảng cách từ {lo:g} đến {hi:g}")
    for d, a, b in group:
        rows = conn.execute(
            "SELECT job_id, job_title, location, LEFT(description, 160) FROM jobs "
            "WHERE job_id IN (%s, %s) ORDER BY job_id", (a, b)).fetchall()
        md.append(f"- Khoảng cách {d:.4f}")
        for job_id, title, loc, desc in rows:
            md.append(f"  - #{job_id} | {title} | {loc} | {' '.join(desc.split())}...")
    md.append("")

RESULT_DIR.mkdir(exist_ok=True)
(RESULT_DIR / "duplicate_threshold.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
print(f"\nĐã lưu: {RESULT_DIR / 'duplicate_threshold.md'}")
