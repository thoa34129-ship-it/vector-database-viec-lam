"""Views cho app cvs - Quản lý và xử lý CV."""
import os
import time
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.db import connection

from core import services
from core.cv_parser import extract_text, parse_cv, build_cv_text
from cvs.forms import CVUploadForm, CVReviewForm
from cvs.models import UserCV


@login_required
def upload_cv(request):
    """Bước 1: Tải file CV lên và tự động trích xuất thông tin."""
    if request.method == 'POST':
        form = CVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = form.cleaned_data['file']
            file_type = uploaded_file.name.split('.')[-1].lower()
            
            # Khởi tạo đối tượng CV trong database
            cv = UserCV.objects.create(
                user=request.user,
                title=form.cleaned_data['title'],
                file=uploaded_file,
                file_type=file_type,
                is_public=form.cleaned_data.get('is_public', True),
                is_confirmed=False
            )
            
            # Trích xuất văn bản từ file vừa lưu
            try:
                full_path = cv.file.path
                raw_text = extract_text(full_path, file_type)
                cv.raw_text = raw_text
                
                # Phân tích các thông tin từ text
                parsed = parse_cv(raw_text)
                cv.full_name = parsed.get('full_name', '')
                cv.skills = parsed.get('skills', '')
                cv.education = parsed.get('education', '')
                cv.experience = parsed.get('experience', '')
                cv.projects = parsed.get('projects', '')
                cv.certificates = parsed.get('certificates', '')
                cv.save()
                
                messages.success(request, 'Đã trích xuất thông tin CV thành công! Vui lòng kiểm tra và hoàn thiện.')
                return redirect('review_cv', cv_id=cv.id)
            except Exception as e:
                messages.error(request, f'Lỗi khi đọc file CV: {str(e)}')
                cv.delete()
    else:
        form = CVUploadForm()
        
    return render(request, 'cvs/upload.html', {'form': form})


@login_required
def review_cv(request, cv_id):
    """Bước 2: Người dùng kiểm tra, chỉnh sửa thông tin trích xuất và xác nhận tạo vector."""
    cv = get_object_or_404(UserCV, id=cv_id, user=request.user)
    
    if request.method == 'POST':
        form = CVReviewForm(request.POST, instance=cv)
        if form.is_valid():
            cv_obj = form.save(commit=False)
            
            # Chuẩn hóa nội dung tổng hợp từ các trường
            parsed_dict = {
                'full_name': cv_obj.full_name,
                'skills': cv_obj.skills,
                'education': cv_obj.education,
                'experience': cv_obj.experience,
                'projects': cv_obj.projects,
                'certificates': cv_obj.certificates,
            }
            combined_text = build_cv_text(parsed_dict)
            if not combined_text:
                combined_text = cv_obj.raw_text or cv_obj.title
                
            cv_obj.cv_text = combined_text
            cv_obj.is_confirmed = True
            cv_obj.save()
            
            # Tạo Embedding và lưu vào pgvector
            try:
                services.create_cv_embedding(cv_obj.id, combined_text)
                messages.success(request, 'CV của bạn đã được xác nhận và sẵn sàng nhận gợi ý việc làm!')
            except Exception as e:
                messages.warning(request, f'Đã lưu CV nhưng chưa thể tạo vector embedding: {str(e)}')
                
            return redirect('my_cvs')
    else:
        form = CVReviewForm(instance=cv)
        
    return render(request, 'cvs/review.html', {'form': form, 'cv': cv})


@login_required
def my_cvs(request):
    """Quản lý danh sách CV của tôi."""
    cv_list = UserCV.objects.filter(user=request.user)
    return render(request, 'cvs/my_cvs.html', {'cv_list': cv_list})


@login_required
def delete_cv(request, cv_id):
    """Xóa CV cá nhân."""
    cv = get_object_or_404(UserCV, id=cv_id, user=request.user)
    if request.method == 'POST':
        # Xóa file vật lý
        if cv.file and os.path.exists(cv.file.path):
            try:
                os.remove(cv.file.path)
            except OSError:
                pass
        cv.delete()
        messages.success(request, 'Đã xóa CV thành công.')
    return redirect('my_cvs')


@login_required
def toggle_cv_visibility(request, cv_id):
    """Chuyển đổi trạng thái chia sẻ/riêng tư của CV."""
    cv = get_object_or_404(UserCV, id=cv_id, user=request.user)
    if request.method == 'POST':
        cv.is_public = not cv.is_public
        cv.save()
        status_text = 'Công khai (Nhà tuyển dụng có thể tìm thấy)' if cv.is_public else 'Riêng tư'
        messages.info(request, f'Đã cập nhật trạng thái CV "{cv.title}" thành: {status_text}')
    return redirect('my_cvs')


# ---------- Chức năng 2: Job Recommendation từ CV ----------
def cv_recommendations(request):
    """Gợi ý việc làm phù hợp với CV (chọn CV cá nhân hoặc dán văn bản)."""
    user_cvs = []
    if request.user.is_authenticated:
        user_cvs = UserCV.objects.filter(user=request.user, is_confirmed=True)
        
    # Danh sách mẫu candidates từ database nếu muốn chọn
    sample_candidates = []
    with connection.cursor() as cursor:
        cursor.execute("SELECT candidate_id, full_name, desired_title, location FROM candidates ORDER BY candidate_id LIMIT 30")
        columns = [col.name for col in cursor.description]
        sample_candidates = [dict(zip(columns, row)) for row in cursor.fetchall()]

    results = None
    elapsed_ms = 0
    input_text = ""
    selected_cv_id = request.GET.get('cv_id')
    sample_id = request.GET.get('sample_id')
    mode = request.GET.get('mode', 'my_cv' if (user_cvs and user_cvs.exists()) else 'paste')
    location = request.GET.get('location', '').strip()
    min_salary = request.GET.get('min_salary')
    min_salary_val = float(min_salary) if min_salary else None
    num_results = int(request.GET.get('num_results', 10))

    if request.method == 'GET' and ('cv_id' in request.GET or 'sample_id' in request.GET or 'cv_text' in request.GET):
        if mode == 'my_cv' and selected_cv_id:
            try:
                cv_obj = UserCV.objects.get(id=int(selected_cv_id), user=request.user)
                input_text = cv_obj.cv_text or cv_obj.raw_text
            except (UserCV.DoesNotExist, ValueError):
                messages.error(request, 'Không tìm thấy CV đã chọn.')
        elif mode == 'sample' and sample_id:
            with connection.cursor() as cursor:
                cursor.execute("SELECT cv_text FROM candidates WHERE candidate_id = %s", [sample_id])
                row = cursor.fetchone()
                if row:
                    input_text = row[0]
        else:
            input_text = request.GET.get('cv_text', '').strip()

        if input_text:
            start = time.perf_counter()
            try:
                results = services.match_jobs_for_cv(
                    input_text,
                    k=num_results,
                    location=location or None,
                    min_salary=min_salary_val
                )
                elapsed_ms = (time.perf_counter() - start) * 1000
            except Exception as e:
                messages.error(request, f'Lỗi tìm kiếm gợi ý: {str(e)}')

    return render(request, 'cvs/recommend.html', {
        'user_cvs': user_cvs,
        'sample_candidates': sample_candidates,
        'results': results,
        'elapsed_ms': elapsed_ms,
        'input_text': input_text,
        'selected_cv_id': int(selected_cv_id) if selected_cv_id and selected_cv_id.isdigit() else None,
        'sample_id': int(sample_id) if sample_id and sample_id.isdigit() else None,
        'mode': mode,
        'location': location,
        'min_salary': min_salary,
    })
