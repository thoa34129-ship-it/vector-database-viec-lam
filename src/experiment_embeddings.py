"""
Thí nghiệm chọn cấu hình embedding: so sánh số token tối đa (256 và 512) và bố cục văn bản.

Với mỗi cấu hình, script đo:
  1. Thời gian tạo embedding.
  2. Chất lượng tìm kiếm (CV -> tin tuyển dụng, câu hỏi văn bản -> tin tuyển dụng).
  3. Thông tin bị mất khi văn bản dài bị cắt (kỹ năng, yêu cầu, kinh nghiệm...).
  4. Ảnh hưởng của tiền tố query:/passage: (đúng và sai).
Kết quả in ra màn hình và lưu vào results/embedding_experiment.md (và .csv) để đưa vào báo cáo.

Chạy thử nhanh (ít dữ liệu):  python src/experiment_embeddings.py --quick
Chạy đầy đủ:                  python src/experiment_embeddings.py
"""
import csv
import os
import platform
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from db import get_connection
from embedding_utils import (MODEL_NAME, PASSAGE_PREFIX, QUERY_PREFIX, as_passage, as_query,
                             cv_text_clean, encode_passages, encode_queries, job_segments,
                             job_text, segment_spans)

# ---------- Cấu hình thí nghiệm ----------
QUICK = "--quick" in sys.argv
N_JOBS = 500 if QUICK else 3000     # số tin tuyển dụng dùng làm "kho" để tìm (job_id nhỏ nhất)
N_CVS = 60 if QUICK else 300        # số CV dùng làm truy vấn
TOP_K = 10                          # xét 10 kết quả đầu
CHUNK = 250                         # mã hóa từng nhóm 250 tin để hiện tiến độ
RESULT_DIR = Path(__file__).resolve().parent.parent / "results"

CONFIGS = [
    {"name": "256 token", "max_len": 256, "layout": "A"},
    {"name": "512 token", "max_len": 512, "layout": "A"},
    {"name": "256 token, yêu cầu đặt trước mô tả", "max_len": 256, "layout": "B"},
]

# Câu truy vấn viết tay: (câu người dùng có thể gõ, ngành đúng). Bạn có thể sửa hoặc thêm.
KD = "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng"
SX = "sản_xuất_lao_động_phổ_thông_cơ_khí"
MK = "marketing_truyền_thông_quảng_cáo_nội_dung"
TC = "tài_chính_kế_toán_ngân_hàng_bảo_hiểm"
DL = "du_lịch_nhà_hàng_khách_sạn_dịch_vụ"
TK = "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí"
NS = "nhân_sự_hành_chính_pháp_chế_tư_vấn"
XD = "xây_dựng_kiến_trúc_bất_động_sản"
IT = "công_nghệ_thông_tin_kỹ_thuật_số"
LG = "logistics_vận_tải_chuỗi_cung_ứng"
DI = "kỹ_thuật_điện_điện_tử_viễn_thông"
GD = "giáo_dục_đào_tạo_nghiên_cứu"
YT = "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học"
NN = "ngôn_ngữ_dịch_thuật"
NO = "nông_nghiệp_năng_lượng_môi_trường"
TEST_QUERIES = [
    ("lập trình viên web biết Python, JavaScript", IT),
    ("kỹ sư phần mềm, lập trình backend Java", IT),
    ("nhân viên kinh doanh, tư vấn bán hàng", KD),
    ("chăm sóc khách hàng, giải đáp thắc mắc qua điện thoại", KD),
    ("chuyên viên marketing online, chạy quảng cáo Facebook", MK),
    ("biên tập viên nội dung, viết bài chuẩn SEO", MK),
    ("kế toán tổng hợp, lập báo cáo thuế", TC),
    ("nhân viên ngân hàng, tư vấn bảo hiểm", TC),
    ("công nhân sản xuất, vận hành máy tại nhà máy", SX),
    ("kỹ thuật viên cơ khí, bảo trì máy móc", SX),
    ("nhân viên phục vụ nhà hàng, khách sạn", DL),
    ("hướng dẫn viên du lịch, điều hành tour", DL),
    ("thiết kế đồ họa, sử dụng Photoshop và Illustrator", TK),
    ("biên tập video, dựng phim, quay phim", TK),
    ("chuyên viên tuyển dụng, nhân sự", NS),
    ("hành chính văn phòng, thư ký", NS),
    ("kỹ sư xây dựng, giám sát công trình", XD),
    ("môi giới bất động sản, tư vấn dự án", XD),
    ("nhân viên kho, quản lý vận tải", LG),
    ("nhân viên xuất nhập khẩu, làm chứng từ hải quan", LG),
    ("kỹ sư điện, điện tử, viễn thông", DI),
    ("kỹ thuật viên lắp đặt, bảo trì hệ thống điện", DI),
    ("giáo viên, giảng viên đào tạo", GD),
    ("giáo viên mầm non, gia sư", GD),
    ("điều dưỡng, y tá, bác sĩ", YT),
    ("dược sĩ, nhân viên nhà thuốc", YT),
    ("biên dịch viên, phiên dịch tiếng Nhật", NN),
    ("thông dịch tiếng Hàn, tiếng Trung", NN),
    ("kỹ sư nông nghiệp, trồng trọt chăn nuôi", NO),
    ("xử lý nước thải, môi trường, năng lượng", NO),
]


# ---------- Hàm hỗ trợ ----------
def mean_se(values):
    """Trung bình và sai số chuẩn (độ dao động do số mẫu ít)."""
    values = np.asarray(values, dtype=float)
    return values.mean(), values.std(ddof=1) / np.sqrt(len(values))


def fmt(values):
    m, se = mean_se(values)
    return f"{m:.3f} ± {se:.3f}"


def evaluate(query_vecs, job_vecs, job_cats, query_cats):
    """Với mỗi truy vấn: P@10 (tỉ lệ trong 10 kết quả đầu đúng ngành) và Hit@1 (kết quả đầu đúng ngành)."""
    sims = query_vecs @ job_vecs.T                 # vector đã chuẩn hóa nên tích vô hướng = cosine
    top = np.argsort(-sims, axis=1)[:, :TOP_K]
    hits = job_cats[top] == query_cats[:, None]
    return hits.mean(axis=1), hits[:, 0].astype(float)


def encode_with_progress(model, texts, label):
    """Mã hóa tin tuyển dụng theo nhóm, trả về (vector, số giây)."""
    model.encode(["passage: khởi động"] * 8, show_progress_bar=False)    # khởi động trước khi đo giờ
    vecs, total = [], 0.0
    for i in range(0, len(texts), CHUNK):
        t0 = time.time()
        vecs.append(encode_passages(model, texts[i:i + CHUNK]))
        total += time.time() - t0
        print(f"\r  {label}: {min(i + CHUNK, len(texts))}/{len(texts)} tin", end="", flush=True)
    print()
    return np.vstack(vecs), total


def token_counts(tokenizer, texts):
    ids = tokenizer(texts, truncation=False, verbose=False)["input_ids"]
    return np.array([len(x) for x in ids])


def kept_end_chars(tokenizer, texts, max_len):
    """Với mỗi văn bản: ký tự cuối cùng còn lại sau khi cắt xuống max_len token."""
    enc = tokenizer(texts, truncation=True, max_length=max_len,
                    return_offsets_mapping=True, verbose=False)
    return [max((end for _, end in offsets), default=0) for offsets in enc["offset_mapping"]]


def retention(span, kept_end):
    """Phần trăm (0 đến 1) của một đoạn còn lại sau khi cắt."""
    start, end = span
    return 1.0 if end <= start else min(1.0, max(0.0, (kept_end - start) / (end - start)))


def status_counts(fractions):
    """Đếm số đoạn: còn đầy đủ / còn một phần / mất hoàn toàn."""
    f = np.asarray(fractions)
    full, lost = (f >= 0.999).sum(), (f <= 0).sum()
    n = len(f)
    return f"{100*full/n:.1f}% | {100*(n-full-lost)/n:.1f}% | {100*lost/n:.1f}%"


# ---------- 1. Đọc dữ liệu ----------
print(f"Chế độ {'NHANH' if QUICK else 'ĐẦY ĐỦ'}: {N_JOBS} tin, {N_CVS} CV, {len(TEST_QUERIES)} câu truy vấn")
with get_connection() as conn:
    jobs = conn.execute(
        "SELECT job_id, category, job_title, technical_skills, description, requirements_text "
        "FROM jobs WHERE job_id <= %s ORDER BY job_id", (N_JOBS,)).fetchall()
    cvs = conn.execute(
        "SELECT candidate_id, category, cv_text, skills FROM candidates "
        "WHERE candidate_id <= %s ORDER BY candidate_id", (N_CVS,)).fetchall()
    n_jobs_total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
print(f"Đọc được {len(jobs)} tin và {len(cvs)} CV")

job_cats = np.array([r[1] for r in jobs])
cv_cats = np.array([r[1] for r in cvs])
cv_texts = [cv_text_clean(r[2]) for r in cvs]
query_texts = [q for q, _ in TEST_QUERIES]
query_cats = np.array([c for _, c in TEST_QUERIES])

print("Đang tải mô hình...")
from sentence_transformers import SentenceTransformer
model = SentenceTransformer(MODEL_NAME)
tokenizer = model.tokenizer
if not getattr(tokenizer, "is_fast", False):
    sys.exit("Bộ tách từ không hỗ trợ offsets, không phân tích được phần bị cắt.")

# ---------- 2. Thống kê độ dài và phần bị cắt (không cần mô hình chạy) ----------
print("\nĐang phân tích độ dài văn bản...")
rep = []   # các dòng Markdown của báo cáo

job_rows = [(r[2], r[3], r[4], r[5]) for r in jobs]      # title, skills, description, requirements
texts_A = [as_passage(job_text(*row, "A")) for row in job_rows]
cv_q_texts = [as_query(t) for t in cv_texts]
job_tok = token_counts(tokenizer, texts_A)
cv_tok = token_counts(tokenizer, cv_q_texts)


def length_row(name, tok):
    return (f"| {name} | {np.mean(tok):.0f} | {np.median(tok):.0f} | {np.percentile(tok, 90):.0f} | "
            f"{100*(tok > 256).mean():.1f}% | {100*(tok > 512).mean():.1f}% |")


tbl_length = ["| Loại văn bản | Trung bình | Trung vị | Phân vị 90 | Dài hơn 256 token | Dài hơn 512 token |",
              "|---|---|---|---|---|---|",
              length_row(f"Tin tuyển dụng (n={len(jobs)})", job_tok),
              length_row(f"CV (n={len(cvs)})", cv_tok)]

# phần bị cắt của CV: kỹ năng, kinh nghiệm, lương mong muốn
tbl_cv_cut = ["| Giới hạn | Đoạn CV | Đầy đủ | Một phần | Mất hoàn toàn |", "|---|---|---|---|---|"]
for max_len in (256, 512):
    ends = kept_end_chars(tokenizer, cv_q_texts, max_len)
    frac = {"kỹ năng": [], "kinh nghiệm": [], "lương mong muốn": []}
    for text, row, end in zip(cv_q_texts, cvs, ends):
        skills = row[3] or ""
        pos = text.find(skills) if skills else -1
        if pos >= 0:
            frac["kỹ năng"].append(retention((pos, pos + len(skills)), end))
        m = re.search(r"\d+ năm kinh nghiệm|chưa có kinh nghiệm", text)
        if m:
            frac["kinh nghiệm"].append(retention(m.span(), end))
        pos = text.rfind("Lương")
        if pos >= 0:
            frac["lương mong muốn"].append(retention((pos, len(text)), end))
    for name, values in frac.items():
        if values:
            tbl_cv_cut.append(f"| {max_len} token | {name} | {status_counts(values)} |")

# ---------- 3. Chạy từng cấu hình ----------
results, tbl_job_cut = [], ["| Cấu hình | Đoạn của tin | Đầy đủ | Một phần | Mất hoàn toàn |", "|---|---|---|---|---|"]
for cfg in CONFIGS:
    print(f"\n=== Cấu hình: {cfg['name']} ===")
    model.max_seq_length = cfg["max_len"]
    layout = cfg["layout"]

    # a) Phần bị cắt của tin tuyển dụng
    segs = [job_segments(*row, layout) for row in job_rows]
    texts = [as_passage(job_text(*row, layout)) for row in job_rows]
    ends = kept_end_chars(tokenizer, texts, cfg["max_len"])
    for part in ("kỹ năng", "mô tả", "yêu cầu"):
        fr = [retention(segment_spans(s, PASSAGE_PREFIX)[part], e)
              for s, e in zip(segs, ends) if part in dict(s)]
        if fr:
            tbl_job_cut.append(f"| {cfg['name']} | {part} | " + status_counts(fr) + " |")

    # b) Tạo vector cho tin tuyển dụng (có đo giờ)
    job_vecs, secs = encode_with_progress(model, [job_text(*row, layout) for row in job_rows], "tin tuyển dụng")

    # c) Vector cho CV và câu truy vấn, dùng tiền tố đúng (query:) và sai (passage:) để so sánh
    cv_q = encode_queries(model, cv_texts)
    cv_p = encode_passages(model, cv_texts)
    qs_q = encode_queries(model, query_texts)
    qs_p = encode_passages(model, query_texts)

    res = {"name": cfg["name"], "secs": secs, "rate": len(jobs) / secs,
           "est_min": n_jobs_total / (len(jobs) / secs) / 60}
    for key, vecs, cats in (("cv_query", cv_q, cv_cats), ("cv_passage", cv_p, cv_cats),
                            ("txt_query", qs_q, query_cats), ("txt_passage", qs_p, query_cats)):
        p, h = evaluate(vecs, job_vecs, job_cats, cats)
        res[key + "_p"], res[key + "_h"] = p, h
    results.append(res)
    print(f"  Tạo vector {len(jobs)} tin mất {secs:.0f} giây ({res['rate']:.1f} tin/giây)")

# ---------- 4. Dựng báo cáo ----------
rep += [
    "# Kết quả thí nghiệm cấu hình embedding", "",
    f"- Ngày chạy: {datetime.now():%d/%m/%Y %H:%M}",
    f"- Mô hình: {MODEL_NAME} (vector 384 chiều)",
    f"- Máy: {platform.processor() or platform.machine()}, {os.cpu_count()} luồng CPU, Python {platform.python_version()}",
    f"- Dữ liệu: kho {len(jobs)} tin tuyển dụng (ngẫu nhiên trong {n_jobs_total}), {len(cvs)} CV truy vấn, "
    f"{len(TEST_QUERIES)} câu truy vấn viết tay",
    "- Đánh giá: một kết quả được tính là đúng nếu tin tuyển dụng cùng ngành với CV hoặc câu truy vấn. "
    f"P@{TOP_K} = tỉ lệ kết quả đúng trong {TOP_K} kết quả đầu, Hit@1 = kết quả đầu tiên có đúng không. "
    "Số liệu dạng `trung bình ± sai số chuẩn`.", "",
    "## 1. Thời gian tạo embedding", "",
    f"| Cấu hình | Thời gian cho {len(jobs)} tin (giây) | Tin/giây | Ước tính cho {n_jobs_total} tin (phút) |",
    "|---|---|---|---|",
]
rep += [f"| {r['name']} | {r['secs']:.0f} | {r['rate']:.1f} | {r['est_min']:.0f} |" for r in results]

rep += ["", "## 2. Chất lượng tìm kiếm (dùng tiền tố đúng)", "",
        "| Cấu hình | CV → tin: P@10 | CV → tin: Hit@1 | Câu truy vấn → tin: P@10 | Câu truy vấn → tin: Hit@1 |",
        "|---|---|---|---|---|"]
rep += [f"| {r['name']} | {fmt(r['cv_query_p'])} | {fmt(r['cv_query_h'])} | "
        f"{fmt(r['txt_query_p'])} | {fmt(r['txt_query_h'])} |" for r in results]

rep += ["", "## 3. Ảnh hưởng của tiền tố (P@10)", "",
        "Phía tìm kiếm (CV, câu truy vấn) dùng `query:` là đúng, `passage:` là đối chứng. "
        "Tin tuyển dụng luôn dùng `passage:`.", "",
        "| Cấu hình | CV: `query:` (đúng) | CV: `passage:` | Câu truy vấn: `query:` (đúng) | Câu truy vấn: `passage:` |",
        "|---|---|---|---|---|"]
rep += [f"| {r['name']} | {fmt(r['cv_query_p'])} | {fmt(r['cv_passage_p'])} | "
        f"{fmt(r['txt_query_p'])} | {fmt(r['txt_passage_p'])} |" for r in results]

rep += ["", "## 4. Độ dài văn bản (đơn vị: token)", ""] + tbl_length
rep += ["", "## 5. Thông tin bị mất khi cắt", "",
        "### 5.1 Tin tuyển dụng", ""] + tbl_job_cut
rep += ["", "### 5.2 CV", ""] + tbl_cv_cut
rep += ["", "## Lưu ý khi đọc kết quả", "",
        "- CV là dữ liệu giả lập sinh từ chính các tin tuyển dụng nên kết quả CV → tin có thể đẹp hơn thực tế.",
        "- Ngành là nhãn thô; hai ngành gần nhau (ví dụ kinh doanh và marketing) có thể bị tính sai dù kết quả hợp lý.",
        "- Hai cấu hình chênh nhau trong phạm vi sai số chuẩn thì chưa đủ cơ sở kết luận là khác nhau.",
        "- Thời gian phụ thuộc máy và các chương trình đang chạy cùng lúc."]

RESULT_DIR.mkdir(exist_ok=True)
(RESULT_DIR / "embedding_experiment.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
with open(RESULT_DIR / "embedding_experiment.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["cau_hinh", "giay", "tin_moi_giay", "uoc_tinh_phut_toan_bo", "cv_P@10", "cv_Hit@1",
                "truyvan_P@10", "truyvan_Hit@1", "cv_P@10_sai_tien_to", "truyvan_P@10_sai_tien_to"])
    for r in results:
        w.writerow([r["name"], f"{r['secs']:.1f}", f"{r['rate']:.2f}", f"{r['est_min']:.1f}",
                    f"{r['cv_query_p'].mean():.4f}", f"{r['cv_query_h'].mean():.4f}",
                    f"{r['txt_query_p'].mean():.4f}", f"{r['txt_query_h'].mean():.4f}",
                    f"{r['cv_passage_p'].mean():.4f}", f"{r['txt_passage_p'].mean():.4f}"])

print("\n" + "=" * 60 + "\n" + "\n".join(rep))
print(f"\nĐã lưu: {RESULT_DIR / 'embedding_experiment.md'} và .csv")
