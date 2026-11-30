"""
Hàm dùng chung cho phần embedding: cấu hình, tiền tố query/passage, dựng văn bản.

QUY TẮC TIỀN TỐ của mô hình E5:
  - "passage: " cho văn bản được LƯU trong database để người khác tìm ra (tin tuyển dụng, CV).
  - "query: "   cho văn bản đóng vai NGƯỜI TÌM (câu người dùng gõ, CV đem đi tìm việc).
Mọi nơi trong dự án phải dùng encode_passages / encode_queries bên dưới để không gắn nhầm.
"""
import ast
import re

# ---------- Cấu hình (chốt lại sau khi chạy experiment_embeddings.py) ----------
MODEL_NAME = "intfloat/multilingual-e5-small"
MAX_SEQ_LENGTH = 512     # số token tối đa cho mỗi văn bản (tạm đặt 512 = ít bị cắt nhất)
TEXT_LAYOUT = "A"        # "A": mô tả rồi tới yêu cầu | "B": yêu cầu rồi tới mô tả

QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "


# ---------- Tiền tố ----------
def _add_prefix(text, prefix):
    text = text.strip()
    if text.startswith((QUERY_PREFIX, PASSAGE_PREFIX)):
        raise ValueError("Văn bản đã có tiền tố, không gắn lần hai: " + text[:40])
    return prefix + text


def as_passage(text):
    return _add_prefix(text, PASSAGE_PREFIX)





def encode_passages(model, texts, batch_size=32):
    """Tạo vector cho văn bản được lưu (tin tuyển dụng, CV trong database)."""
    return model.encode([as_passage(t) for t in texts], batch_size=batch_size,
                        normalize_embeddings=True, show_progress_bar=False)

QUERY_PREFIX = "query: "
def as_query(text):
    return _add_prefix(text, QUERY_PREFIX)

def encode_queries(model, texts, batch_size=32):
    return model.encode([as_query(t) for t in texts], batch_size=batch_size,
                        normalize_embeddings=True, show_progress_bar=False)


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


def job_segments(title, skills, description, requirements, layout=None):
    """Chia tin tuyển dụng thành các đoạn có tên, theo thứ tự sẽ ghép vào văn bản."""
    layout = layout or TEXT_LAYOUT
    desc = ("mô tả", one_line(description))
    req = ("yêu cầu", one_line(requirements))
    segs = [("tiêu đề", one_line(title))]
    skills = clean_list(skills)
    if skills:
        segs.append(("kỹ năng", "Kỹ năng: " + skills))
    segs += [req, desc] if layout == "B" else [desc, req]
    return [(name, text) for name, text in segs if text]


def job_text(title, skills, description, requirements, layout=None):
    return ". ".join(t for _, t in job_segments(title, skills, description, requirements, layout))


def segment_spans(segments, prefix):
    """Vị trí (ký tự bắt đầu, kết thúc) của từng đoạn trong chuỗi 'prefix + đoạn1. đoạn2. ...'."""
    spans, pos = {}, len(prefix)
    for name, text in segments:
        spans[name] = (pos, pos + len(text))
        pos += len(text) + 2          # 2 ký tự của ". "
    return spans


def cv_text_clean(cv_text):
    return one_line(cv_text)
