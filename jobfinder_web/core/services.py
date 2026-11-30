"""
Search service layer - port từ src/search.py.

5 chức năng tìm kiếm vector + các chức năng bổ sung cho Django.
Dùng django.db.connection thay cho psycopg trực tiếp.
"""
from django.conf import settings
from django.db import connection

from core.embedding import embed_query, embed_passage, job_text, job_text_from_form, cv_text_clean

EF_SEARCH = settings.HNSW_EF_SEARCH
DUPLICATE_THRESHOLD = settings.DUPLICATE_THRESHOLD


def _setup_connection():
    """Đặt tham số HNSW cho connection hiện tại."""
    with connection.cursor() as cursor:
        cursor.execute(f"SET hnsw.ef_search = {EF_SEARCH}")
        try:
            cursor.execute("SET hnsw.iterative_scan = relaxed_order")
        except Exception:
            pass


def _fetch_dicts(cursor):
    """Chuyển kết quả cursor thành list of dicts."""
    columns = [col.name for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


# ---------- Chức năng 1: Semantic Job Search ----------
def search_jobs_by_text(query, k=10, location=None, min_salary=None):
    """Tìm việc bằng ngôn ngữ tự nhiên."""
    vec = embed_query(query)
    return _search_jobs(vec, k, location, min_salary)


# ---------- Chức năng 2: Job Recommendation ----------
def match_jobs_for_cv(cv_text, k=10, location=None, min_salary=None):
    """Tìm việc phù hợp với nội dung CV."""
    vec = embed_query(cv_text_clean(cv_text))
    return _search_jobs(vec, k, location, min_salary)


# ---------- Chức năng 3: Candidate Search ----------
def find_candidates_for_job(job_id, k=10, location=None):
    """Tìm ứng viên phù hợp với tin tuyển dụng."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT job_title, technical_skills, description, requirements_text "
            "FROM jobs WHERE job_id = %s", [job_id]
        )
        row = cursor.fetchone()
    if row is None:
        raise ValueError(f"Không có tin số {job_id}")

    vec = embed_query(job_text(*row))

    # Tìm trong bảng candidates (CV giả lập)
    results = _search_candidates_table(vec, k, location)

    # Tìm trong bảng user_cvs (CV thật, chỉ những CV công khai)
    user_cv_results = _search_user_cvs(vec, k, location)

    # Gộp và sắp xếp theo khoảng cách
    combined = results + user_cv_results
    combined.sort(key=lambda r: r['distance'])
    return combined[:k]


# ---------- Chức năng 4: Similar Job Search ----------
def find_similar_jobs(job_id, k=10):
    """Tìm các tin tương tự một tin (dùng vector đã lưu)."""
    vec = _stored_vector(job_id)
    rows = _search_jobs(vec, k + 1)
    return [r for r in rows if r['job_id'] != job_id][:k]


# ---------- Chức năng 5: Duplicate Job Detection ----------
def find_duplicate_matches(job_id, threshold=None, max_similar=10, max_duplicates=20):
    """Phát hiện tin trùng lặp."""
    if threshold is None:
        threshold = DUPLICATE_THRESHOLD

    vec = _stored_vector(job_id)
    if vec is None:
        raise ValueError("Tin tuyển dụng chưa có embedding.")

    _setup_connection()
    duplicates = []
    similar = []

    with connection.cursor() as cursor:
        if max_duplicates:
            cursor.execute(
                "SELECT job_id, job_title, location, salary, experience_required, "
                "company_name, posted_by_id, "
                "embedding <=> %s::vector AS distance "
                "FROM jobs WHERE job_id <> %s AND embedding IS NOT NULL "
                "AND embedding <=> %s::vector <= %s "
                "ORDER BY embedding <=> %s::vector LIMIT %s",
                [vec, job_id, vec, threshold, vec, max_duplicates]
            )
            duplicates = _fetch_dicts(cursor)
            duplicates.sort(key=lambda r: r['distance'])

        if max_similar:
            cursor.execute(
                "SELECT job_id, job_title, location, salary, experience_required, "
                "company_name, posted_by_id, "
                "embedding <=> %s::vector AS distance "
                "FROM jobs WHERE job_id <> %s AND embedding IS NOT NULL "
                "AND embedding <=> %s::vector > %s "
                "ORDER BY embedding <=> %s::vector LIMIT %s",
                [vec, job_id, vec, threshold, vec, max_similar]
            )
            similar = _fetch_dicts(cursor)
            similar.sort(key=lambda r: r['distance'])

    return {"duplicates": duplicates, "similar": similar}


# ---------- Hàm nội bộ ----------
def _search_jobs(vec, k, location=None, min_salary=None):
    """Tìm kiếm vector trong bảng jobs."""
    _setup_connection()
    clauses, params = [], []

    if location:
        clauses.append("location ILIKE %s")
        params.append(f"%{location}%")
    if min_salary is not None and min_salary > 0:
        clauses.append("salary_min >= %s")
        params.append(min_salary)

    where = ("WHERE " + " AND ".join(clauses) + " ") if clauses else ""

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT job_id, job_title, location, category, experience_required, "
            "salary, salary_min, salary_max, company_name, posted_by_id, "
            "embedding <=> %s::vector AS distance "
            f"FROM jobs {where}ORDER BY embedding <=> %s::vector LIMIT %s",
            [vec] + params + [vec, k]
        )
        rows = _fetch_dicts(cursor)

    rows.sort(key=lambda r: r['distance'])
    return rows


def _search_candidates_table(vec, k, location=None):
    """Tìm kiếm trong bảng candidates (CV giả lập)."""
    where, params = "", []
    if location:
        where = "WHERE location ILIKE %s "
        params = [f"%{location}%"]

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT candidate_id, full_name, desired_title, location, "
            "experience_years, expected_salary, "
            "embedding <=> %s::vector AS distance "
            f"FROM candidates {where}"
            "ORDER BY embedding <=> %s::vector LIMIT %s",
            [vec] + params + [vec, k]
        )
        return _fetch_dicts(cursor)


def _search_user_cvs(vec, k, location=None):
    """Tìm kiếm trong bảng user_cvs (CV thật, chỉ công khai)."""
    try:
        clauses = ["is_public = true", "is_confirmed = true"]
        params = []
        if location:
            clauses.append("full_name IS NOT NULL")  # placeholder filter

        where = "WHERE " + " AND ".join(clauses)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id as candidate_id, full_name, title as desired_title, "
                "'CV người dùng' as location, "
                "0 as experience_years, 0 as expected_salary, "
                "embedding <=> %s::vector AS distance "
                f"FROM user_cvs {where} "
                "AND embedding IS NOT NULL "
                "ORDER BY embedding <=> %s::vector LIMIT %s",
                [vec] + params + [vec, k]
            )
            results = _fetch_dicts(cursor)
            # Đánh dấu để phân biệt với candidates
            for r in results:
                r['is_user_cv'] = True
            return results
    except Exception:
        # Bảng user_cvs chưa tồn tại
        return []


def _stored_vector(job_id):
    """Lấy vector đã lưu của một tin tuyển dụng."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT embedding::text FROM jobs WHERE job_id = %s", [job_id]
        )
        row = cursor.fetchone()
    if row is None:
        raise ValueError(f"Không có tin số {job_id}")
    if row[0] is None:
        raise ValueError("Tin tuyển dụng chưa có embedding.")
    return row[0]


def get_job_detail(job_id):
    """Lấy chi tiết một tin tuyển dụng."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT job_id, job_title, location, category, experience_required, "
            "contract_type, salary, salary_min, salary_max, qualifications, "
            "technical_skills, soft_skills, benefits, description, requirements_text, "
            "company_name, posted_by_id, created_at "
            "FROM jobs WHERE job_id = %s", [job_id]
        )
        row = cursor.fetchone()
        if row is None:
            return None
        columns = [col.name for col in cursor.description]
        return dict(zip(columns, row))


def create_job_embedding(job_id, title, company, location, skills,
                         description, requirements, benefits):
    """Tạo và lưu embedding cho tin tuyển dụng."""
    text = job_text_from_form(title, company, location, skills,
                              description, requirements, benefits)
    vec = embed_passage(text)
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE jobs SET embedding = %s::vector WHERE job_id = %s",
            [vec, job_id]
        )


def create_cv_embedding(cv_id, cv_text):
    """Tạo và lưu embedding cho CV người dùng."""
    from core.embedding import cv_text_clean
    vec = embed_passage(cv_text_clean(cv_text))
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE user_cvs SET embedding = %s::vector WHERE id = %s",
            [vec, cv_id]
        )


def get_job_options(limit=None):
    """Lấy danh sách tin tuyển dụng cho dropdown."""
    sql = (
        "SELECT job_id, job_title, location, salary, experience_required "
        "FROM jobs WHERE embedding IS NOT NULL ORDER BY job_title, location"
    )
    if limit:
        sql += f" LIMIT {int(limit)}"
    with connection.cursor() as cursor:
        cursor.execute(sql)
        return _fetch_dicts(cursor)
