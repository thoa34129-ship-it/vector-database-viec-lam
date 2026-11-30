"""
Embedding service layer - port từ src/embedding_utils.py.

Quản lý model E5 singleton và các hàm tạo vector cho Django.
Giữ nguyên logic tiền tố query:/passage: và cấu hình từ dự án gốc.
"""
import ast
import re
import threading

from django.conf import settings

# ---------- Cấu hình (giữ nguyên từ dự án gốc) ----------
MODEL_NAME = settings.EMBEDDING_MODEL_NAME
MAX_SEQ_LENGTH = settings.EMBEDDING_MAX_SEQ_LENGTH
TEXT_LAYOUT = settings.EMBEDDING_TEXT_LAYOUT

QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "

# ---------- Singleton model ----------
_model = None
_model_lock = threading.Lock()


def get_model():
    """Lazy-load sentence transformer model (thread-safe singleton)."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer
                _model = SentenceTransformer(MODEL_NAME)
                _model.max_seq_length = MAX_SEQ_LENGTH
    return _model


# ---------- Tiền tố E5 ----------
def _add_prefix(text, prefix):
    text = text.strip()
    if text.startswith((QUERY_PREFIX, PASSAGE_PREFIX)):
        raise ValueError("Văn bản đã có tiền tố: " + text[:40])
    return prefix + text


def as_passage(text):
    return _add_prefix(text, PASSAGE_PREFIX)


def as_query(text):
    return _add_prefix(text, QUERY_PREFIX)


def encode_passages(model, texts, batch_size=32):
    """Tạo vector cho văn bản được lưu (passage:)."""
    return model.encode(
        [as_passage(t) for t in texts],
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
    )


def encode_queries(model, texts, batch_size=32):
    """Tạo vector cho văn bản tìm kiếm (query:)."""
    return model.encode(
        [as_query(t) for t in texts],
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
    )


# ---------- Dựng văn bản ----------
def one_line(text):
    """Gộp mọi khoảng trắng và xuống dòng thành một dấu cách."""
    return re.sub(r"\s+", " ", text or "").strip()


def clean_list(value):
    """Chuỗi dạng "['a', 'b']" -> "a, b"."""
    if not value:
        return ""
    try:
        return ", ".join(str(x).strip() for x in ast.literal_eval(value))
    except (ValueError, SyntaxError):
        return one_line(value)


def job_text(title, skills, description, requirements, layout=None):
    """Ghép thông tin tin tuyển dụng thành văn bản để tạo embedding."""
    layout = layout or TEXT_LAYOUT
    segs = [one_line(title)]

    skills_clean = clean_list(skills)
    if skills_clean:
        segs.append("Kỹ năng: " + skills_clean)

    desc = one_line(description)
    req = one_line(requirements)

    if layout == "B":
        if req:
            segs.append(req)
        if desc:
            segs.append(desc)
    else:
        if desc:
            segs.append(desc)
        if req:
            segs.append(req)

    return ". ".join(s for s in segs if s)


def job_text_from_form(title, company, location, skills, description,
                       requirements, benefits):
    """Ghép thông tin từ form đăng tin thành văn bản để tạo embedding."""
    parts = [one_line(title)]
    if company:
        parts.append(f"Công ty: {one_line(company)}")
    if location:
        parts.append(f"Địa điểm: {one_line(location)}")
    if skills:
        parts.append(f"Kỹ năng: {one_line(skills)}")
    if description:
        parts.append(one_line(description))
    if requirements:
        parts.append(one_line(requirements))
    if benefits:
        parts.append(one_line(benefits))
    return ". ".join(parts)


def cv_text_clean(cv_text):
    """Chuẩn hóa text CV."""
    return one_line(cv_text)


def embed_query(text):
    """Tạo vector cho câu tìm kiếm, trả về chuỗi PostgreSQL."""
    vec = encode_queries(get_model(), [text])[0]
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def embed_passage(text):
    """Tạo vector cho văn bản lưu trữ, trả về chuỗi PostgreSQL."""
    vec = encode_passages(get_model(), [text])[0]
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
