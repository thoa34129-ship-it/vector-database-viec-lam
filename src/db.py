"""
Cấu hình kết nối PostgreSQL dùng chung cho cả dự án.
Đặt biến môi trường JOBFINDER_DB_PASSWORD trước khi kết nối.
"""
import os

import psycopg

DB_HOST = "localhost"
DB_PORT = 5432
DB_NAME = "jobfinder"
DB_USER = "postgres"


def get_connection():
    """Mở một kết nối tới database jobfinder."""
    password = os.environ["JOBFINDER_DB_PASSWORD"]
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=password,
    )


if __name__ == "__main__":
    # Chạy riêng file này để thử kết nối:  python src/db.py
    with get_connection() as conn:
        version = conn.execute("SELECT version()").fetchone()[0]
        ext = conn.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
        print("Kết nối thành công!")
        print("PostgreSQL:", version)
        print("pgvector:", ext[0] if ext else "CHƯA BẬT")
