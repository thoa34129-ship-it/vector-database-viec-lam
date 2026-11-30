"""
Bước 6 - Tạo embedding (vector) cho CV và tin tuyển dụng, lưu vào cột embedding.

Mô hình: intfloat/multilingual-e5-small (đa ngôn ngữ, có tiếng Việt, vector 384 chiều).
Số token tối đa và bố cục văn bản được chọn trong embedding_utils.py sau khi chạy
experiment_embeddings.py. Vector lưu trong database dùng tiền tố "passage: ".
Script lưu tiến độ sau mỗi lô, nếu bị ngắt giữa chừng thì chạy lại sẽ làm tiếp,
không phải làm lại từ đầu.

Chạy thử nhanh (100 dòng mỗi bảng, để ước lượng thời gian):
    python src/create_embeddings.py --test
Chạy đầy đủ:
    python src/create_embeddings.py
"""
import sys
import time

from db import get_connection
from embedding_utils import (MAX_SEQ_LENGTH, MODEL_NAME, TEXT_LAYOUT, cv_text_clean,
                             encode_passages, job_text)

# ---------- Cấu hình ----------
# MODEL_NAME, MAX_SEQ_LENGTH, TEXT_LAYOUT nằm trong embedding_utils.py
ENCODE_BATCH = 32        # số văn bản đưa vào mô hình cùng lúc
DB_BATCH = 128           # số dòng xử lý và lưu vào database mỗi lô
TEST_MODE = "--test" in sys.argv
TEST_LIMIT = 100


# ---------- Hàm hỗ trợ ----------
def to_vector_str(vec):
    """Mảng số -> chuỗi '[0.1,0.2,...]' để PostgreSQL ép sang kiểu vector."""
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def embed_table(conn, model, table, id_col, text_cols, build_text, limit=None):
    """Tạo embedding cho các dòng của bảng chưa có vector. Trả về tốc độ (dòng/giây)."""
    total = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    todo = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE embedding IS NULL").fetchone()[0]
    if limit:
        todo = min(todo, limit)
    print(f"\n[{table}] tổng {total} dòng, cần tạo vector cho {todo} dòng")
    if todo == 0:
        return None

    done, last_id, start = 0, 0, time.time()
    while done < todo:
        n = min(DB_BATCH, todo - done)
        rows = conn.execute(
            f"SELECT {id_col}, {', '.join(text_cols)} FROM {table} "
            f"WHERE embedding IS NULL AND {id_col} > %s ORDER BY {id_col} LIMIT %s",
            (last_id, n),
        ).fetchall()
        if not rows:
            break

        texts = [build_text(*r[1:]) for r in rows]
        vectors = encode_passages(model, texts, batch_size=ENCODE_BATCH)
        
        with conn.cursor() as cur:
            cur.executemany(
                f"UPDATE {table} SET embedding = %s::vector WHERE {id_col} = %s",
                [(to_vector_str(v), r[0]) for v, r in zip(vectors, rows)],
            )
        conn.commit()          # lưu tiến độ sau mỗi lô

        last_id = rows[-1][0]
        done += len(rows)
        elapsed = time.time() - start
        rate = done / elapsed
        eta_min = (todo - done) / rate / 60
        print(f"\r  {done}/{todo} dòng | {rate:.1f} dòng/giây | còn khoảng {eta_min:.1f} phút   ",
              end="", flush=True)
    print()
    return done / (time.time() - start)


# ---------- Chạy chính ----------
print("Đang tải mô hình (lần đầu cần tải khoảng 470 MB, các lần sau dùng bản đã lưu)...")
from sentence_transformers import SentenceTransformer   # import chậm nên đặt ở đây

model = SentenceTransformer(MODEL_NAME)
model.max_seq_length = MAX_SEQ_LENGTH
print(f"Đã tải mô hình {MODEL_NAME} | tối đa {MAX_SEQ_LENGTH} token | bố cục tin: {TEXT_LAYOUT}")
if TEST_MODE:
    print(f"*** CHẠY THỬ: chỉ xử lý {TEST_LIMIT} dòng mỗi bảng ***")

limit = TEST_LIMIT if TEST_MODE else None
with get_connection() as conn:
    embed_table(conn, model, "candidates", "candidate_id", ["cv_text"], cv_text_clean, limit)
    job_rate = embed_table(
        conn, model, "jobs", "job_id",
        ["job_title", "technical_skills", "description", "requirements_text"],
        lambda title, skills, desc, req: job_text(title, skills, desc, req, TEXT_LAYOUT), limit,
    )

    # ---------- Kiểm tra ----------
    n_job = conn.execute("SELECT COUNT(embedding), COUNT(*) FROM jobs").fetchone()
    n_cv = conn.execute("SELECT COUNT(embedding), COUNT(*) FROM candidates").fetchone()
    print(f"\nĐã có vector: jobs {n_job[0]}/{n_job[1]}, candidates {n_cv[0]}/{n_cv[1]}")

    if TEST_MODE and job_rate:
        print(f"Ước tính chạy đầy đủ {n_job[1]} tin: khoảng {n_job[1] / job_rate / 60:.0f} phút")

    print("\nThử nhanh: tìm 3 tin gần nhất với CV số 1")
    rows = conn.execute(
        "SELECT c.desired_title, j.job_id, j.job_title, j.embedding <=> c.embedding AS distance "
        "FROM candidates c, jobs j "
        "WHERE c.candidate_id = 1 AND j.embedding IS NOT NULL AND c.embedding IS NOT NULL "
        "ORDER BY j.embedding <=> c.embedding LIMIT 3"
    ).fetchall()
    if rows:
        print(f"  CV số 1 muốn vị trí: {rows[0][0]}")
        for _, job_id, title, dist in rows:
            print(f"  - tin #{job_id}: {title} (khoảng cách cosine {dist:.4f})")
