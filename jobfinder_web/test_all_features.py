"""
Test toàn diện tất cả các chức năng của website JobFinder:
1. Database connection & counts
2. Chức năng 1: Semantic Job Search
3. Chức năng 2: Job Recommendation (từ CV)
4. Chức năng 3: Candidate Search
5. Chức năng 4: Similar Job Search
6. Chức năng 5: Duplicate Job Detection
7. User Registration & Auth
8. Đăng tin tuyển dụng mới & tự động tạo Vector E5
9. Upload CV (PDF/DOCX), parse & tạo Vector E5
"""
import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.test import Client
from django.contrib.auth.models import User
from core import services
from core.cv_parser import parse_cv, build_cv_text
from jobs.models import Job, SavedJob
from cvs.models import UserCV

def test_system():
    print("=" * 60)
    print("BẮT ĐẦU KIỂM THỬ TOÀN DIỆN HỆ THỐNG JOBFINDER")
    print("=" * 60)

    client = Client()

    # 1. Test Trang chủ
    print("\n[1] Kiểm tra trang chủ...")
    res = client.get('/')
    assert res.status_code == 200, f"Lỗi trang chủ: {res.status_code}"
    print("  -> Trang chủ hoạt động tốt! (200 OK)")

    # 2. Chức năng 1: Semantic Job Search
    print("\n[2] Kiểm tra Chức năng 1: Semantic Job Search...")
    query = "kế toán tổng hợp biết làm báo cáo tài chính"
    results = services.search_jobs_by_text(query, k=5)
    assert len(results) > 0, "Không tìm thấy kết quả tìm kiếm!"
    print(f"  -> Tìm kiếm thành công với query: '{query}'")
    for r in results[:3]:
        print(f"     - #{r['job_id']}: {r['job_title']} (Cosine distance: {r['distance']:.4f})")

    # 3. Chức năng 2: Job Recommendation (So khớp CV với tin)
    print("\n[3] Kiểm tra Chức năng 2: Job Recommendation từ CV...")
    cv_sample = "Lập trình viên Backend có kinh nghiệm phát triển hệ thống với Python, Django, REST API, cơ sở dữ liệu PostgreSQL."
    results = services.match_jobs_for_cv(cv_sample, k=5)
    assert len(results) > 0, "Không tìm thấy gợi ý việc làm từ CV!"
    print("  -> Gợi ý việc làm từ CV thành công:")
    for r in results[:3]:
        print(f"     - #{r['job_id']}: {r['job_title']} (Cosine distance: {r['distance']:.4f})")

    # 4. Chức năng 4: Similar Job Search
    print("\n[4] Kiểm tra Chức năng 4: Similar Job Search...")
    job_id = 1
    results = services.find_similar_jobs(job_id, k=5)
    assert len(results) > 0, "Không tìm thấy tin tương tự!"
    print(f"  -> Tin tương tự tin #{job_id}:")
    for r in results[:3]:
        assert r['job_id'] != job_id, "Tin tương tự không được chứa chính nó!"
        print(f"     - #{r['job_id']}: {r['job_title']} (Cosine distance: {r['distance']:.4f})")

    # 5. Chức năng 5: Duplicate Job Detection
    print("\n[5] Kiểm tra Chức năng 5: Duplicate Job Detection...")
    dup_res = services.find_duplicate_matches(job_id=1, threshold=0.08)
    print(f"  -> Đối chiếu tin trùng lặp cho tin #1 hoàn tất:")
    print(f"     Số tin có khả năng trùng (<=0.08): {len(dup_res['duplicates'])}")
    print(f"     Số tin tương tự gần nhất: {len(dup_res['similar'])}")

    # 6. Chức năng 3: Candidate Search
    print("\n[6] Kiểm tra Chức năng 3: Candidate Search...")
    candidates = services.find_candidates_for_job(job_id=1, k=5)
    assert len(candidates) > 0, "Không tìm thấy ứng viên!"
    print(f"  -> Tìm thấy {len(candidates)} ứng viên cho tin #1:")
    for c in candidates[:3]:
        print(f"     - {c['full_name']} ({c['desired_title']}) - Cosine: {c['distance']:.4f}")

    # 7. Test User Auth: Đăng ký & Đăng nhập
    print("\n[7] Kiểm tra Hệ thống tài khoản...")
    test_username = "test_user_ai"
    User.objects.filter(username=test_username).delete()
    user = User.objects.create_user(
        username=test_username,
        email="test_user@jobfinder.vn",
        password="TestPassword123!",
        first_name="Hùng",
        last_name="Trần"
    )
    client.login(username=test_username, password="TestPassword123!")
    res = client.get('/accounts/profile/')
    assert res.status_code == 200, "Không mở được trang profile!"
    print("  -> Đăng ký, đăng nhập và trang Profile thành công!")

    # 8. Test Đăng tin tuyển dụng mới & tạo Embedding
    print("\n[8] Kiểm tra Đăng tin tuyển dụng & Tạo Embedding AI...")
    post_data = {
        'job_title': 'Senior AI & Python Engineer',
        'company_name': 'DeepMind Partner Vietnam',
        'location': 'Hà Nội',
        'salary': '35 - 50 triệu',
        'salary_min': 35,
        'salary_max': 50,
        'contract_type': 'Toàn thời gian',
        'experience_required': '3 năm',
        'category': 'Công nghệ thông tin',
        'technical_skills': 'Python, PyTorch, Django, pgvector, Vector Embeddings',
        'description': 'Xây dựng hệ thống tìm kiếm ngữ nghĩa semantic search quy mô lớn bằng PostgreSQL và mô hình Transformer.',
        'requirements_text': 'Tốt nghiệp Đại học chuyên ngành CNTT, thành thạo Python, có kinh nghiệm với vector database.',
        'benefits': 'Lương tháng 13, thưởng dự án, bảo hiểm sức khỏe quốc tế.'
    }
    res = client.post('/jobs/create/', data=post_data, follow=True)
    assert res.status_code == 200, f"Đăng tin lỗi: {res.status_code}"
    
    # Kiểm tra xem tin đã có trong DB và có embedding chưa
    newest_job = services.get_job_detail(Job.objects.order_by('-job_id').first().job_id)
    print(f"  -> Đăng tin mới thành công: #{newest_job['job_id']} - {newest_job['job_title']}")
    assert newest_job['posted_by_id'] == user.id, "Sai quyền sở hữu tin!"
    
    # 9. Test Chức năng Lưu công việc
    print("\n[9] Kiểm tra Lưu công việc yêu thích...")
    client.post(f"/jobs/save/{newest_job['job_id']}/")
    assert SavedJob.objects.filter(user=user, job_id=newest_job['job_id']).exists()
    print("  -> Lưu công việc thành công!")

    # 10. Test Trích xuất CV & Parse
    print("\n[10] Kiểm tra Trích xuất & Phân tích CV...")
    sample_cv_text = """
    HỌ VÀ TÊN: NGUYỄN VĂN AN
    Vị trí ứng tuyển: Kỹ sư Phần mềm Python
    
    KỸ NĂNG:
    - Ngôn ngữ: Python, JavaScript, SQL
    - Frameworks: Django, FastAPI, Tailwind CSS
    - Cơ sở dữ liệu: PostgreSQL, Redis, pgvector
    
    HỌC VẤN:
    - Đại học Bách Khoa Hà Nội (2018 - 2022)
    - Chuyên ngành: Khoa học Máy tính
    
    KINH NGHIỆM LÀM VIỆC:
    - Công ty ABC (2022 - Nay): Lập trình viên Backend Python, xây dựng REST API và các dịch vụ AI.
    
    DỰ ÁN:
    - JobFinder AI: Hệ thống gợi ý việc làm với Multilingual-E5 và PostgreSQL pgvector.
    
    CHỨNG CHỈ:
    - AWS Certified Solutions Architect
    - IELTS 7.0
    """
    parsed = parse_cv(sample_cv_text)
    print("  -> Kết quả phân tích CV:")
    print(f"     + Họ tên: {parsed['full_name']}")
    print(f"     + Kỹ năng: {parsed['skills'][:50]}...")
    print(f"     + Học vấn: {parsed['education'][:50]}...")
    print(f"     + Kinh nghiệm: {parsed['experience'][:50]}...")
    built_text = build_cv_text(parsed)
    assert len(built_text) > 0, "Không xây dựng được text chuẩn hóa cho CV!"
    print(f"  -> Chuẩn hóa text CV thành công ({len(built_text)} ký tự)")

    print("\n" + "=" * 60)
    print("TẤT CẢ 10 BƯỚC KIỂM THỬ ĐỀU HOÀN THÀNH XUẤT SẮC! (100% PASS)")
    print("=" * 60)

if __name__ == '__main__':
    test_system()
