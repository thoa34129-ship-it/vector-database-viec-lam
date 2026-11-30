"""
Bước 8 - Năm chức năng tìm kiếm bằng vector (dùng chung cho demo dòng lệnh và giao diện Streamlit).

  1. search_jobs_by_text      : tìm việc bằng câu mô tả tự nhiên
  2. match_jobs_for_cv        : tìm việc phù hợp với một CV
  3. find_candidates_for_job  : tìm ứng viên phù hợp với một tin tuyển dụng
  4. find_similar_jobs        : tìm các tin tương tự một tin
  5. find_duplicate_jobs      : phát hiện tin trùng hoặc gần trùng

Quy tắc tiền tố (xem embedding_utils.py):
  - Văn bản đi tìm (câu gõ, CV, tin đem đi tìm ứng viên) -> "query: "
  - Văn bản đã lưu trong database (tin, CV) -> "passage: " (đã gắn lúc tạo vector)
  - Chức năng 4 và 5 so sánh hai vector đã lưu với nhau nên không cần gọi mô hình.
Khoảng cách dùng là cosine (toán tử <=>): càng nhỏ càng giống.
"""
import psycopg

from db import get_connection
from embedding_utils import (MAX_SEQ_LENGTH, MODEL_NAME, TEXT_LAYOUT, cv_text_clean,
                             encode_queries, job_text)

EF_SEARCH = 100              # số ứng viên index HNSW duyệt khi tìm (chọn từ benchmark_index.py)
DUPLICATE_THRESHOLD = 0.02   # khoảng cách tối đa để coi là trùng (chọn từ explore_duplicates.py)

_model = None
def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL_NAME)
        _model.max_seq_length = MAX_SEQ_LENGTH
    return _model


def embed_query(text):
    vec = encode_queries(get_model(), [text])[0]
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def connect():
    """Mở kết nối và đặt các tham số tìm kiếm của index HNSW."""
    conn = get_connection()
    conn.autocommit = True
    conn.execute(f"SET hnsw.ef_search = {EF_SEARCH}")
    try:
        # khi có điều kiện WHERE, index tự tìm tiếp cho đến khi đủ kết quả (pgvector 0.8 trở lên)
        conn.execute("SET hnsw.iterative_scan = relaxed_order")
    except psycopg.Error:
        pass
    return conn


def _fetch_dicts(cursor):
    columns = [d.name for d in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _search_jobs(conn, vec, k, location=None, min_salary=None):
    clauses, params = [], []
    if location:
        clauses.append("location ILIKE %s")
        params.append(f"%{location}%")
    if min_salary is not None:
        clauses.append("salary_min >= %s")         
        params.append(min_salary)
    where = ("WHERE " + " AND ".join(clauses) + " ") if clauses else ""

    cursor = conn.execute(
        "SELECT job_id, job_title, location, category, experience_required, salary, "
        "salary_min, salary_max, embedding <=> %s::vector AS distance "
        f"FROM jobs {where}ORDER BY embedding <=> %s::vector LIMIT %s",
        [vec] + params + [vec, k],
    )
    rows = _fetch_dicts(cursor)
    rows.sort(key=lambda r: r["distance"])     
    return rows


def _stored_vector(conn, job_id):
    row = conn.execute("SELECT embedding::text FROM jobs WHERE job_id = %s", (job_id,)).fetchone()
    if row is None:
        raise ValueError(f"Không có tin số {job_id}")
    return row[0]


# ---------- 5 chức năng ----------
def search_jobs_by_text(conn, query, k=10, location=None, min_salary=None):
    return _search_jobs(conn, embed_query(query), k, location, min_salary)


def match_jobs_for_cv(conn, cv_text, k=10, location=None, min_salary=None):
    """2. Tìm việc phù hợp với nội dung một CV."""
    return _search_jobs(conn, embed_query(cv_text_clean(cv_text)), k, location, min_salary)


def find_candidates_for_job(conn, job_id, k=10, location=None):
    """3. Tìm ứng viên (CV) phù hợp với một tin tuyển dụng."""
    row = conn.execute(
        "SELECT job_title, technical_skills, description, requirements_text FROM jobs WHERE job_id = %s",
        (job_id,)).fetchone()
    if row is None:
        raise ValueError(f"Không có tin số {job_id}")
    vec = embed_query(job_text(*row, TEXT_LAYOUT))      # tin đóng vai người đi tìm -> query:

    where, params = "", []
    if location:
        where, params = "WHERE location ILIKE %s ", [f"%{location}%"]
    cursor = conn.execute(
        "SELECT candidate_id, full_name, desired_title, location, experience_years, expected_salary, "
        f"embedding <=> %s::vector AS distance FROM candidates {where}"
        "ORDER BY embedding <=> %s::vector LIMIT %s",
        [vec] + params + [vec, k],
    )
    return _fetch_dicts(cursor)


def find_similar_jobs(conn, job_id, k=10):
    """4. Tìm các tin tương tự một tin (dùng vector đã lưu, bỏ chính tin đó)."""
    rows = _search_jobs(conn, _stored_vector(conn, job_id), k + 1)
    return [r for r in rows if r["job_id"] != job_id][:k]


def find_duplicate_matches(conn, job_id, threshold=DUPLICATE_THRESHOLD,
                           max_similar=10, max_duplicates=20):
    """Trả về tin dưới ngưỡng và tin gần nhất nhưng nằm ngoài ngưỡng."""
    source = conn.execute(
        "SELECT embedding::text FROM jobs WHERE job_id = %s", (job_id,)
    ).fetchone()
    if source is None:
        raise ValueError(f"Không tìm thấy tin tuyển dụng có mã {job_id}.")
    if source[0] is None:
        raise ValueError("Tin tuyển dụng đã chọn chưa có embedding nên chưa thể đối chiếu.")
    if not 0 <= max_similar <= 10 or max_duplicates < 0:
        raise ValueError("Số lượng kết quả nằm ngoài giới hạn cho phép.")

    vector = source[0]
    duplicate_rows = _fetch_dicts(conn.execute(
        "SELECT job_id, job_title, location, salary, experience_required, "
        "embedding <=> %s::vector AS distance "
        "FROM jobs WHERE job_id <> %s AND embedding IS NOT NULL "
        "AND embedding <=> %s::vector <= %s "
        "ORDER BY embedding <=> %s::vector LIMIT %s",
        (vector, job_id, vector, threshold, vector, max_duplicates),
    )) if max_duplicates else []
    duplicate_rows.sort(key=lambda row: row["distance"])

    similar_rows = _fetch_dicts(conn.execute(
        "SELECT job_id, job_title, location, salary, experience_required, "
        "embedding <=> %s::vector AS distance "
        "FROM jobs WHERE job_id <> %s AND embedding IS NOT NULL "
        "AND embedding <=> %s::vector > %s "
        "ORDER BY embedding <=> %s::vector LIMIT %s",
        (vector, job_id, vector, threshold, vector, max_similar),
    )) if max_similar else []
    similar_rows.sort(key=lambda row: row["distance"])

    return {"duplicates": duplicate_rows, "similar": similar_rows}


def find_duplicate_jobs(conn, job_id, threshold=DUPLICATE_THRESHOLD, max_results=20):
    """5. Tìm các tin trùng hoặc gần trùng: khoảng cách tới tin này không quá threshold."""
    return find_duplicate_matches(
        conn, job_id, threshold=threshold, max_similar=0, max_duplicates=max_results
    )["duplicates"]
