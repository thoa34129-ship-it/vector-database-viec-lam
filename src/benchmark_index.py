"""
Bước 7 - Index HNSW và đo hiệu năng tìm kiếm vector.

Script làm lần lượt:
  1. Tìm kiếm CHÍNH XÁC (quét toàn bộ bảng, chưa có index) -> đo thời gian, lưu kết quả đúng.
  2. Tạo index HNSW -> đo thời gian tạo và dung lượng.
  3. Tìm kiếm bằng index (GẦN ĐÚNG) với vài mức ef_search -> đo thời gian và recall.
  4. Tìm kiếm KẾT HỢP vector + điều kiện SQL (địa điểm, lương) -> xem index xử lý bộ lọc ra sao.
  5. EXPLAIN ANALYZE để xem kế hoạch thực thi của PostgreSQL.
Kết quả in ra màn hình và lưu vào results/index_benchmark.md để đưa vào báo cáo.

Chạy (từ thư mục JobFinder):  python src/benchmark_index.py
"""
import os
import platform
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import psycopg

from db import get_connection

# ---------- Cấu hình ----------
N_QUERIES = 200                  # số CV dùng làm vector truy vấn
TOP_K = 10                       # lấy 10 kết quả gần nhất
EF_SEARCH_LIST = [10, 40, 100, 200]
INDEX_NAME = "jobs_embedding_hnsw"
HNSW_M = 16                      # số liên kết của mỗi nút trong đồ thị HNSW
HNSW_EF_CONSTRUCTION = 64        # độ kỹ khi xây đồ thị
FILTER_SQL = "location ILIKE %s AND salary_min >= %s"
FILTER_PARAMS = ("%hà nội%", 10)
FILTER_TEXT = "location ILIKE '%hà nội%' AND salary_min >= 10"
RESULT_DIR = Path(__file__).resolve().parent.parent / "results"


# ---------- Hàm hỗ trợ ----------
def search(conn, qvec, filtered=False):
    """Tìm TOP_K tin gần nhất với vector qvec. Trả về (danh sách job_id, thời gian ms)."""
    sql, params = "SELECT job_id FROM jobs ", []
    if filtered:
        sql += f"WHERE {FILTER_SQL} "
        params += list(FILTER_PARAMS)
    sql += "ORDER BY embedding <=> %s::vector LIMIT %s"    # <=> là khoảng cách cosine
    params += [qvec, TOP_K]
    t0 = time.perf_counter()
    ids = [r[0] for r in conn.execute(sql, params).fetchall()]
    return ids, (time.perf_counter() - t0) * 1000


def run_all(conn, qvecs, filtered=False):
    for q in qvecs[:5]:                 # chạy khởi động, không tính giờ
        search(conn, q, filtered)
    results, times = [], []
    for q in qvecs:
        ids, ms = search(conn, q, filtered)
        results.append(ids)
        times.append(ms)
    return results, np.array(times)


def recall(approx, exact):
    """Trung bình tỉ lệ kết quả đúng (so với kết quả chính xác) mà tìm gần đúng tìm được."""
    return float(np.mean([len(set(a) & set(e)) / len(e) for a, e in zip(approx, exact) if e]))


def avg_rows(results):
    return float(np.mean([len(r) for r in results]))


def ms_stats(t):
    return f"{t.mean():.1f} | {np.median(t):.1f} | {np.percentile(t, 95):.1f}"


def try_set(conn, name, value):
    """Thử đặt một tham số; trả về False nếu phiên bản pgvector không hỗ trợ."""
    try:
        conn.execute(f"SET {name} = {value}")
        return True
    except psycopg.Error:
        return False


def explain(conn, qvec, use_index):
    conn.execute(f"SET enable_indexscan = {'on' if use_index else 'off'}")
    conn.execute(f"SET enable_seqscan = {'off' if use_index else 'on'}")
    rows = conn.execute(
        "EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF) SELECT job_id FROM jobs "
        "ORDER BY embedding <=> %s::vector LIMIT %s", (qvec, TOP_K)).fetchall()
    conn.execute("SET enable_indexscan = on")
    conn.execute("SET enable_seqscan = on")
    # rút gọn dãy 384 số của vector cho dễ đọc
    return [re.sub(r"'\[[^\]]*\]'::vector", "'[...]'::vector", r[0]) for r in rows]


# ---------- Chuẩn bị ----------
with get_connection() as conn:
    conn.autocommit = True      # mỗi lệnh chạy độc lập, lỗi một lệnh không làm hỏng các lệnh sau

    n_jobs, n_jobs_vec = conn.execute("SELECT COUNT(*), COUNT(embedding) FROM jobs").fetchone()
    n_cv_vec = conn.execute("SELECT COUNT(embedding) FROM candidates").fetchone()[0]
    if n_jobs_vec < n_jobs or n_cv_vec < N_QUERIES:
        sys.exit(f"Chưa đủ vector (jobs {n_jobs_vec}/{n_jobs}, CV có vector {n_cv_vec}). "
                 "Hãy chạy xong create_embeddings.py trước.")

    pg_version = conn.execute("SHOW server_version").fetchone()[0]
    vec_version = conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()[0]
    print(f"PostgreSQL {pg_version}, pgvector {vec_version}, {n_jobs} tin có vector")

    # vector truy vấn: lấy vector của N_QUERIES CV đầu tiên (dạng chuỗi '[0.1,0.2,...]')
    qvecs = [r[0] for r in conn.execute(
        "SELECT embedding::text FROM candidates WHERE embedding IS NOT NULL "
        "ORDER BY candidate_id LIMIT %s", (N_QUERIES,)).fetchall()]

    conn.execute(f"DROP INDEX IF EXISTS {INDEX_NAME}")   # bắt đầu từ trạng thái chưa có index
    conn.execute("ANALYZE jobs")

    # ---------- 1. Tìm kiếm chính xác (chưa có index) ----------
    print(f"\n[1] Tìm kiếm chính xác, {N_QUERIES} truy vấn...")
    exact, t_exact = run_all(conn, qvecs)
    exact_f, t_exact_f = run_all(conn, qvecs, filtered=True)
    table_size = conn.execute("SELECT pg_size_pretty(pg_table_size('jobs'))").fetchone()[0]
    print(f"    trung bình {t_exact.mean():.1f} ms/truy vấn")
    plan_exact = explain(conn, qvecs[0], use_index=False)

    # ---------- 2. Tạo index HNSW ----------
    print("\n[2] Tạo index HNSW...")
    conn.execute("SET maintenance_work_mem = '512MB'")
    t0 = time.time()
    conn.execute(f"CREATE INDEX {INDEX_NAME} ON jobs USING hnsw (embedding vector_cosine_ops) "
                 f"WITH (m = {HNSW_M}, ef_construction = {HNSW_EF_CONSTRUCTION})")
    
    build_s = time.time() - t0
    conn.execute("ANALYZE jobs")
    
    index_size = conn.execute("SELECT pg_size_pretty(pg_relation_size(%s::regclass))",
                              (INDEX_NAME,)).fetchone()[0]
    print(f"    mất {build_s:.1f} giây, dung lượng index {index_size}")

    conn.execute("SET enable_seqscan = off")       # ép PostgreSQL dùng index để đo cho đúng
    plan_index = explain(conn, qvecs[0], use_index=True)

    # ---------- 3. Tìm kiếm bằng index (gần đúng) ----------
    print("\n[3] Tìm kiếm bằng index HNSW...")
    conn.execute("SET enable_seqscan = off")
    rows_ann = []
    for ef in EF_SEARCH_LIST:
        conn.execute(f"SET hnsw.ef_search = {ef}")
        res, t = run_all(conn, qvecs)
        r = recall(res, exact)
        rows_ann.append((ef, t, r))
        print(f"    ef_search={ef}: {t.mean():.1f} ms, recall@{TOP_K} = {r:.3f}")

    # ---------- 4. Tìm kiếm kết hợp vector + điều kiện SQL ----------
    print("\n[4] Tìm kiếm kết hợp với điều kiện SQL...")
    matching = conn.execute(f"SELECT COUNT(*) FROM jobs WHERE {FILTER_SQL}", FILTER_PARAMS).fetchone()[0]
    rows_hybrid = [("Chính xác (không index)", None, t_exact_f, 1.0, avg_rows(exact_f))]
    for ef in (40, 200):
        conn.execute(f"SET hnsw.ef_search = {ef}")
        res, t = run_all(conn, qvecs, filtered=True)
        rows_hybrid.append((f"HNSW, ef_search={ef}", ef, t, recall(res, exact_f), avg_rows(res)))
    conn.execute("SET hnsw.ef_search = 40")
    iterative = try_set(conn, "hnsw.iterative_scan", "relaxed_order")
    if iterative:
        res, t = run_all(conn, qvecs, filtered=True)
        rows_hybrid.append(("HNSW, ef_search=40 + iterative_scan", 40, t, recall(res, exact_f), avg_rows(res)))
        conn.execute("SET hnsw.iterative_scan = off")
    for r in rows_hybrid:
        print(f"    {r[0]}: {r[2].mean():.1f} ms, trả về trung bình {r[4]:.1f}/{TOP_K} dòng, recall {r[3]:.3f}")
    conn.execute("SET enable_seqscan = on")

# ---------- Báo cáo ----------
speedup = t_exact.mean() / rows_ann[1][1].mean()
md = [
    "# Kết quả đo hiệu năng tìm kiếm vector (index HNSW)", "",
    f"- Ngày chạy: {datetime.now():%d/%m/%Y %H:%M}",
    f"- PostgreSQL {pg_version}, pgvector {vec_version}",
    f"- Máy: {platform.processor() or platform.machine()}, {os.cpu_count()} luồng CPU",
    f"- Dữ liệu: bảng jobs {n_jobs} dòng, vector 384 chiều, độ đo cosine (`<=>`); dung lượng bảng {table_size}",
    f"- Truy vấn: {N_QUERIES} CV, mỗi truy vấn lấy {TOP_K} tin gần nhất",
    f"- Index: `CREATE INDEX {INDEX_NAME} ON jobs USING hnsw (embedding vector_cosine_ops) "
    f"WITH (m = {HNSW_M}, ef_construction = {HNSW_EF_CONSTRUCTION})`",
    f"- Thời gian tạo index: {build_s:.1f} giây; dung lượng index: {index_size}", "",
    "## 1. Tìm kiếm không có điều kiện: chính xác so với index HNSW", "",
    "Recall@10 = tỉ lệ trong 10 kết quả đúng (do tìm chính xác) mà index tìm lại được. "
    "ef_search là số ứng viên index duyệt khi tìm: càng lớn càng chính xác, càng chậm.", "",
    "| Phương pháp | ef_search | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Recall@10 |",
    "|---|---|---|---|---|---|",
    f"| Chính xác (quét toàn bộ bảng) | - | {ms_stats(t_exact)} | 1.000 |",
]
md += [f"| Index HNSW | {ef} | {ms_stats(t)} | {r:.3f} |" for ef, t, r in rows_ann]
md += ["", f"Với ef_search = 40 (mặc định), index nhanh hơn tìm chính xác khoảng {speedup:.1f} lần.", "",
       "## 2. Tìm kiếm kết hợp vector và điều kiện SQL", "",
       f"Điều kiện: `{FILTER_TEXT}` ({matching} trong {n_jobs} tin thỏa điều kiện). "
       "Cột 'Số dòng trả về' là số kết quả thực sự nhận được trên tối đa 10; recall tính so với tìm chính xác "
       "có cùng điều kiện.", "",
       "| Phương pháp | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Số dòng trả về | Recall@10 |",
       "|---|---|---|---|---|---|"]
md += [f"| {name} | {ms_stats(t)} | {rows:.1f} | {r:.3f} |" for name, _, t, r, rows in rows_hybrid]
if not iterative:
    md += ["", "(Phiên bản pgvector này không hỗ trợ iterative_scan nên bỏ qua dòng đó.)"]
md += ["", "## 3. Kế hoạch thực thi (EXPLAIN ANALYZE) của một truy vấn", "",
       "Không có index:", "```"] + plan_exact + ["```", "", "Có index HNSW:", "```"] + plan_index + ["```", "",
       "## Lưu ý khi đọc kết quả", "",
       "- Index HNSW là tìm kiếm GẦN ĐÚNG: nhanh hơn nhưng có thể bỏ sót một số kết quả (recall < 1).",
       "- Khi có điều kiện WHERE, index chỉ duyệt một số ứng viên rồi mới lọc, nên có thể trả về ít hơn 10 dòng.",
       "- Vector truy vấn lấy từ vector CV đã lưu; mục tiêu là so sánh index với tìm chính xác, không đánh giá chất lượng ngữ nghĩa.",
       "- Thời gian phụ thuộc máy, bộ nhớ đệm và các chương trình đang chạy; số liệu chỉ có giá trị tương đối."]

RESULT_DIR.mkdir(exist_ok=True)
(RESULT_DIR / "index_benchmark.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n" + "=" * 60 + "\n" + "\n".join(md))
print(f"\nĐã lưu: {RESULT_DIR / 'index_benchmark.md'}")
