"""Giao diện JobFinder cho năm chức năng tìm kiếm việc làm và ứng viên."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st

import search

st.set_page_config(page_title="JobFinder", layout="wide")

st.markdown(
    """
    <style>
    :root {
        --jf-green: #176b55;
        --jf-ink: #18312b;
        --jf-muted: #62736e;
        --jf-line: #dce7e2;
        --jf-paper: #f5f8f6;
    }
    .stApp { background: var(--jf-paper); color: var(--jf-ink); }
    [data-testid="stHeader"] { background: transparent; }
    h1, h2, h3 { color: var(--jf-ink); }
    div.stButton > button[kind="primary"] {
        background: var(--jf-green);
        border-color: var(--jf-green);
    }
    [data-testid="stCaptionContainer"] { color: var(--jf-muted); }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_conn():
    """Giữ một kết nối database cho phiên làm việc, tự mở lại nếu đã đóng."""
    conn = st.session_state.get("conn")
    if conn is None or conn.closed:
        conn = search.connect()
        st.session_state["conn"] = conn
    return conn


def fetch_job_options(conn):
    rows = conn.execute(
        "SELECT job_id, job_title, location, salary, experience_required "
        "FROM jobs ORDER BY job_title, location"
    ).fetchall()
    return [dict(zip(("job_id", "job_title", "location", "salary", "experience_required"), row))
            for row in rows]


def fetch_candidate_options(conn):
    rows = conn.execute(
        "SELECT candidate_id, full_name, desired_title, location "
        "FROM candidates ORDER BY full_name, desired_title"
    ).fetchall()
    return [dict(zip(("candidate_id", "full_name", "desired_title", "location"), row))
            for row in rows]


def option_label(item):
    location = item.get("location") or "Địa điểm chưa cập nhật"
    return f"{item.get('job_title', item.get('full_name'))} · {item.get('desired_title', location)}" \
        if "desired_title" in item else f"{item['job_title']} · {location}"


def candidate_option_label(candidate):
    title = candidate.get("desired_title") or "Chưa cập nhật vị trí mong muốn"
    location = candidate.get("location") or "Chưa cập nhật địa điểm"
    return f"{candidate['full_name']} · {title} · {location}"


def render_job_summary(job):
    with st.container(border=True):
        st.markdown(f"**{job['job_title']}**")
        first, second, third = st.columns(3)
        first.markdown("**Địa điểm**")
        first.write(job.get("location") or "Chưa cập nhật")
        second.markdown("**Mức lương**")
        second.write(job.get("salary") or "Thỏa thuận")
        third.markdown("**Kinh nghiệm**")
        third.write(job.get("experience_required") or "Không nêu")


def fetch_job_details(conn, rows):
    job_ids = [row["job_id"] for row in rows]
    if not job_ids:
        return {}
    placeholders = ", ".join(["%s"] * len(job_ids))
    details = conn.execute(
        "SELECT job_id, description, requirements_text FROM jobs "
        f"WHERE job_id IN ({placeholders})",
        job_ids,
    ).fetchall()
    return {job_id: {"description": description, "requirements_text": requirements}
            for job_id, description, requirements in details}


def run_search(key, func, *args, **kwargs):
    try:
        started = time.perf_counter()
        with st.spinner("Đang tìm kết quả phù hợp..."):
            rows = func(*args, **kwargs)
        st.session_state[key] = (rows, (time.perf_counter() - started) * 1000)
    except Exception:
        st.session_state[key] = "error"


def show_search_error(saved):
    if saved == "error":
        st.error("Chưa thể hoàn tất tìm kiếm. Vui lòng kiểm tra kết nối và thử lại.")
        return True
    return False


def show_jobs(key):
    saved = st.session_state.get(key)
    if saved is None or show_search_error(saved):
        return
    rows, _elapsed_ms = saved
    if not rows:
        st.info("Chưa tìm thấy tin phù hợp. Hãy thử mô tả khác hoặc điều chỉnh bộ lọc.")
        return

    st.caption(f"Tìm thấy {len(rows)} tin tuyển dụng")
    try:
        details = fetch_job_details(get_conn(), rows)
    except Exception:
        details = {}

    for index, row in enumerate(rows, start=1):
        with st.container(border=True):
            st.markdown(f"#### {row['job_title']}")
            location, salary, experience = st.columns(3)
            location.markdown("**Địa điểm**")
            location.write(row.get("location") or "Chưa cập nhật")
            salary.markdown("**Mức lương**")
            salary.write(row.get("salary") or "Thỏa thuận")
            experience.markdown("**Kinh nghiệm**")
            experience.write(row.get("experience_required") or "Không nêu")
            detail = details.get(row["job_id"], {})
            with st.expander("Xem mô tả và yêu cầu công việc"):
                description = detail.get("description")
                requirements = detail.get("requirements_text")
                if description:
                    st.markdown("**Mô tả công việc**")
                    st.write(description)
                if requirements:
                    st.markdown("**Yêu cầu công việc**")
                    st.write(requirements)
                if not description and not requirements:
                    st.info("Chưa tải được nội dung chi tiết của tin này.")


def fetch_candidate_cvs(conn, rows):
    candidate_ids = [row["candidate_id"] for row in rows]
    if not candidate_ids:
        return {}
    placeholders = ", ".join(["%s"] * len(candidate_ids))
    cvs = conn.execute(
        f"SELECT candidate_id, cv_text FROM candidates WHERE candidate_id IN ({placeholders})",
        candidate_ids,
    ).fetchall()
    return dict(cvs)


def show_candidates(key):
    saved = st.session_state.get(key)
    if saved is None or show_search_error(saved):
        return
    rows, _elapsed_ms = saved
    if not rows:
        st.info("Chưa tìm thấy ứng viên phù hợp. Hãy thử tin khác hoặc điều chỉnh địa điểm.")
        return

    st.caption(f"Tìm thấy {len(rows)} hồ sơ phù hợp")
    try:
        cvs = fetch_candidate_cvs(get_conn(), rows)
    except Exception:
        cvs = {}

    for row in rows:
        with st.container(border=True):
            st.markdown(f"#### {row['full_name']}")
            title, location, experience, salary = st.columns(4)
            title.write(f"**Vị trí mong muốn**\n\n{row.get('desired_title') or 'Chưa cập nhật'}")
            location.write(f"**Địa điểm**\n\n{row.get('location') or 'Chưa cập nhật'}")
            years = row.get("experience_years")
            experience.write(f"**Kinh nghiệm**\n\n{years if years is not None else 'Chưa cập nhật'} năm")
            expected_salary = row.get("expected_salary")
            salary_text = f"{expected_salary:g} triệu/tháng" if expected_salary is not None else "Chưa cập nhật"
            salary.write(f"**Mức lương mong muốn**\n\n{salary_text}")
            with st.expander("Xem nội dung CV"):
                cv_text = cvs.get(row["candidate_id"])
                if cv_text:
                    st.text(cv_text)
                else:
                    st.info("Chưa tải được nội dung CV này.")


def run_duplicate_search(key, conn, job_id, threshold, max_similar):
    try:
        started = time.perf_counter()
        with st.spinner("Đang đối chiếu nội dung tin tuyển dụng..."):
            matches = search.find_duplicate_matches(
                conn, job_id, threshold=threshold, max_similar=max_similar
            )
        elapsed_ms = (time.perf_counter() - started) * 1000
        st.session_state[key] = (matches, elapsed_ms)
    except ValueError as error:
        st.session_state[key] = ("error", str(error))
    except Exception:
        st.session_state[key] = (
            "error", "Chưa thể đối chiếu tin tuyển dụng. Vui lòng kiểm tra kết nối database và thử lại."
        )


def render_duplicate_job(row):
    with st.container(border=True):
        st.markdown(f"#### {row['job_title']}")
        location, salary, experience = st.columns(3)
        location.markdown("**Địa điểm**")
        location.write(row.get("location") or "Chưa cập nhật")
        salary.markdown("**Mức lương**")
        salary.write(row.get("salary") or "Thỏa thuận")
        experience.markdown("**Kinh nghiệm**")
        experience.write(row.get("experience_required") or "Không nêu")
        with st.expander("Thông tin kỹ thuật"):
            st.caption(f"Khoảng cách cosine: {row['distance']:.4f}")


def show_duplicate_results(key):
    saved = st.session_state.get(key)
    if saved is None:
        return
    if saved[0] == "error":
        st.warning(saved[1])
        return

    matches, elapsed_ms = saved
    duplicates = matches["duplicates"]
    similar = matches["similar"]
    if duplicates:
        st.success(f"Tìm thấy {len(duplicates)} tin có khả năng trùng lặp theo ngưỡng đã chọn.")
    else:
        st.info("Chưa tìm thấy tin đủ điều kiện trùng lặp. Các tin tương tự nhất vẫn được hiển thị bên dưới.")
    st.caption(f"Đối chiếu hoàn tất trong {elapsed_ms:.0f} ms. Khoảng cách cosine thấp hơn thể hiện nội dung gần hơn.")

    if duplicates:
        st.markdown("### Tin có khả năng trùng lặp")
        for row in duplicates:
            render_duplicate_job(row)

    if similar:
        st.markdown("### Tin tuyển dụng tương tự nhất")
        for row in similar:
            render_duplicate_job(row)
    elif not duplicates:
        st.info("Không có tin tuyển dụng tương tự để hiển thị.")


def render_job_selector(label, key, job_options):
    if not job_options:
        st.info("Database hiện chưa có tin tuyển dụng để lựa chọn.")
        return None
    return st.selectbox(label, job_options, format_func=option_label, key=key)


st.title("JobFinder")
st.markdown("Tìm công việc phù hợp, khám phá ứng viên và nhận diện những tin có nội dung tương tự.")

with st.sidebar:
    st.header("Tùy chọn")
    result_limit = st.slider("Số kết quả", min_value=3, max_value=20, value=10)
    with st.expander("Thông tin công nghệ"):
        st.write(
            "JobFinder sử dụng mô hình intfloat/multilingual-e5-small để so khớp nội dung "
            "với vector 384 chiều. PostgreSQL, pgvector và chỉ mục HNSW hỗ trợ truy vấn."
        )

try:
    conn = get_conn()
    job_options = fetch_job_options(conn)
    candidate_options = fetch_candidate_options(conn)
except Exception:
    st.error("Không thể kết nối hoặc đọc dữ liệu JobFinder. Vui lòng kiểm tra database rồi tải lại trang.")
    st.stop()

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Tìm việc", "Việc phù hợp với CV", "Tìm ứng viên", "Việc tương tự", "Tin có nội dung tương tự"
])

with tab1:
    st.subheader("Tìm công việc phù hợp")
    query = st.text_input(
        "Bạn đang tìm công việc như thế nào?",
        placeholder="Ví dụ: Kế toán tổng hợp, thành thạo Excel",
        key="q_text",
    )
    location_col, salary_col = st.columns(2)
    location_filter = location_col.text_input("Địa điểm", placeholder="Ví dụ: Hà Nội", key="loc_text")
    min_salary = salary_col.number_input(
        "Mức lương tối thiểu (triệu đồng/tháng)", min_value=0, value=0, key="sal_text"
    )
    if st.button("Tìm việc", type="primary", key="btn_text", disabled=not query.strip()):
        run_search(
            "res_text", search.search_jobs_by_text, get_conn(), query, result_limit,
            location=location_filter.strip() or None, min_salary=min_salary or None,
        )
    show_jobs("res_text")

with tab2:
    st.subheader("Tìm việc phù hợp với hồ sơ")
    mode = st.radio(
        "Chọn nguồn hồ sơ", ["Dán nội dung CV", "Chọn CV mẫu"], horizontal=True, key="cv_mode"
    )
    if mode == "Dán nội dung CV":
        cv_text = st.text_area(
            "Nội dung CV", placeholder="Dán nội dung CV tại đây", height=170, key="cv_paste"
        )
    elif candidate_options:
        st.caption("CV mẫu là dữ liệu mô phỏng, không phải hồ sơ ứng viên thật.")
        sample = st.selectbox(
            "CV mẫu", candidate_options, format_func=candidate_option_label, key="cv_sample"
        )
        try:
            cv_row = conn.execute(
                "SELECT cv_text FROM candidates WHERE candidate_id = %s",
                (sample["candidate_id"],),
            ).fetchone()
            cv_text = cv_row[0] if cv_row else ""
        except Exception:
            cv_text = ""
            st.error("Không tải được CV mẫu. Vui lòng thử lại.")
        st.text_area("Nội dung CV để kiểm tra", cv_text, height=170, disabled=True, key="cv_sample_view")
    else:
        cv_text = ""
        st.info("Database hiện chưa có CV mẫu. Bạn vẫn có thể chọn “Dán nội dung CV”.")

    location_col, salary_col = st.columns(2)
    cv_location = location_col.text_input("Địa điểm", placeholder="Ví dụ: Hà Nội", key="loc_cv")
    cv_min_salary = salary_col.number_input(
        "Mức lương tối thiểu (triệu đồng/tháng)", min_value=0, value=0, key="sal_cv"
    )
    if st.button("Tìm việc phù hợp", type="primary", key="btn_cv", disabled=not cv_text.strip()):
        run_search(
            "res_cv", search.match_jobs_for_cv, get_conn(), cv_text, result_limit,
            location=cv_location.strip() or None, min_salary=cv_min_salary or None,
        )
    show_jobs("res_cv")

with tab3:
    st.subheader("Tìm ứng viên phù hợp")
    selected_job = render_job_selector("Tin tuyển dụng", "job_for_candidates", job_options)
    if selected_job:
        render_job_summary(selected_job)
    candidate_location = st.text_input(
        "Địa điểm ứng viên (tùy chọn)", placeholder="Ví dụ: Hà Nội", key="loc_cand"
    )
    if st.button(
        "Tìm ứng viên", type="primary", key="btn_cand", disabled=selected_job is None
    ):
        run_search(
            "res_cand", search.find_candidates_for_job, conn, selected_job["job_id"],
            result_limit, location=candidate_location.strip() or None,
        )
    show_candidates("res_cand")

with tab4:
    st.subheader("Khám phá các tin tuyển dụng tương tự")
    selected_job = render_job_selector("Chọn tin tuyển dụng", "job_for_similar", job_options)
    if selected_job:
        render_job_summary(selected_job)
    if st.button(
        "Tìm việc tương tự", type="primary", key="btn_similar", disabled=selected_job is None
    ):
        run_search(
            "res_similar", search.find_similar_jobs, conn, selected_job["job_id"], result_limit
        )
    show_jobs("res_similar")

with tab5:
    st.subheader("Phát hiện tin có nội dung gần trùng")
    st.write(
        "Tìm tin có nội dung gần giống để hỗ trợ rà soát. Độ tương đồng vector không tự xác nhận "
        "hai tin là cùng một tin; hãy kiểm tra nội dung trước khi kết luận."
    )
    st.caption("Nguồn dữ liệu hiện không có trường công ty; kết quả chỉ hiển thị các thông tin đang có.")
    selected_job = render_job_selector("Chọn tin cần đối chiếu", "job_for_duplicates", job_options)
    if selected_job:
        render_job_summary(selected_job)
    threshold_options = [0.02, 0.05, 0.08, 0.10]
    if search.DUPLICATE_THRESHOLD not in threshold_options:
        threshold_options.append(search.DUPLICATE_THRESHOLD)
        threshold_options.sort()
    with st.expander("Cài đặt nâng cao"):
        duplicate_threshold = st.select_slider(
            "Ngưỡng khoảng cách cosine",
            options=threshold_options,
            value=search.DUPLICATE_THRESHOLD,
            format_func=lambda value: f"{value:.2f}",
            key="dup_threshold",
        )
        st.caption("Khoảng cách càng nhỏ thì hai tin càng giống nhau. Các mức này chưa được hiệu chuẩn thành tỷ lệ trùng lặp.")
        similar_limit = st.slider(
            "Số tin tương tự tối đa", min_value=5, max_value=10, value=10, key="dup_similar_limit"
        )
    if st.button(
        "Tìm tin tương tự", type="primary", key="btn_dup", disabled=selected_job is None
    ):
        run_duplicate_search(
            "res_dup", conn, selected_job["job_id"], duplicate_threshold, similar_limit,
        )
    show_duplicate_results("res_dup")
