"""Views cho app jobs."""
import time

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core import services
from jobs.forms import JobPostForm, JobSearchForm
from jobs.models import Job, SavedJob


def home(request):
    """Trang chủ."""
    # Đếm thống kê
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM jobs")
        job_count = cursor.fetchone()[0]
        try:
            cursor.execute("SELECT COUNT(*) FROM user_cvs WHERE is_confirmed = true")
            cv_count = cursor.fetchone()[0]
        except Exception:
            cv_count = 0
    return render(request, 'home.html', {
        'job_count': job_count,
        'cv_count': cv_count,
    })


# ---------- Chức năng 1: Semantic Job Search ----------
def job_search(request):
    """Tìm kiếm việc làm bằng ngôn ngữ tự nhiên."""
    form = JobSearchForm(request.GET or None)
    results = None
    elapsed_ms = 0
    query = ''

    if form.is_valid():
        query = form.cleaned_data['query']
        location = form.cleaned_data.get('location') or None
        min_salary = form.cleaned_data.get('min_salary') or None
        num_results = form.cleaned_data.get('num_results') or 10

        start = time.perf_counter()
        try:
            results = services.search_jobs_by_text(
                query, k=num_results, location=location, min_salary=min_salary
            )
            elapsed_ms = (time.perf_counter() - start) * 1000
        except Exception as e:
            messages.error(request, f'Lỗi tìm kiếm: {str(e)}')

    return render(request, 'jobs/search.html', {
        'form': form,
        'results': results,
        'elapsed_ms': elapsed_ms,
        'query': query,
    })


def job_detail(request, job_id):
    """Trang chi tiết công việc."""
    job = services.get_job_detail(job_id)
    if job is None:
        messages.error(request, 'Không tìm thấy tin tuyển dụng.')
        return redirect('job_search')

    is_saved = False
    if request.user.is_authenticated:
        is_saved = SavedJob.objects.filter(user=request.user, job_id=job_id).exists()

    return render(request, 'jobs/detail.html', {
        'job': job,
        'is_saved': is_saved,
    })


# ---------- Chức năng 4: Similar Job Search ----------
def similar_jobs(request):
    """Tìm các tin tuyển dụng tương tự."""
    job_options = services.get_job_options(limit=1000)
    results = None
    selected_job = None
    elapsed_ms = 0

    job_id = request.GET.get('job_id')
    num_results = int(request.GET.get('num_results', 10))

    if job_id:
        job_id = int(job_id)
        selected_job = services.get_job_detail(job_id)
        start = time.perf_counter()
        try:
            results = services.find_similar_jobs(job_id, k=num_results)
            elapsed_ms = (time.perf_counter() - start) * 1000
        except Exception as e:
            messages.error(request, f'Lỗi: {str(e)}')

    return render(request, 'jobs/similar.html', {
        'job_options': job_options,
        'selected_job': selected_job,
        'results': results,
        'elapsed_ms': elapsed_ms,
        'selected_id': job_id,
    })


# ---------- Chức năng 5: Duplicate Job Detection ----------
def duplicate_jobs(request):
    """Phát hiện tin tuyển dụng trùng lặp."""
    job_options = services.get_job_options(limit=1000)
    results = None
    selected_job = None
    elapsed_ms = 0

    job_id = request.GET.get('job_id')
    threshold = float(request.GET.get('threshold', services.DUPLICATE_THRESHOLD))

    if job_id:
        job_id = int(job_id)
        selected_job = services.get_job_detail(job_id)
        start = time.perf_counter()
        try:
            results = services.find_duplicate_matches(
                job_id, threshold=threshold
            )
            elapsed_ms = (time.perf_counter() - start) * 1000
        except Exception as e:
            messages.error(request, f'Lỗi: {str(e)}')

    return render(request, 'jobs/duplicates.html', {
        'job_options': job_options,
        'selected_job': selected_job,
        'results': results,
        'elapsed_ms': elapsed_ms,
        'selected_id': job_id,
        'threshold': threshold,
    })


# ---------- Đăng tin tuyển dụng ----------
@login_required
def create_job(request):
    """Đăng tin tuyển dụng mới."""
    if request.method == 'POST':
        form = JobPostForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO jobs (job_title, company_name, location, salary, "
                    "salary_min, salary_max, contract_type, experience_required, "
                    "category, technical_skills, description, requirements_text, "
                    "benefits, posted_by_id, created_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "RETURNING job_id",
                    [
                        data['job_title'], data['company_name'], data['location'],
                        data.get('salary', ''), data.get('salary_min'),
                        data.get('salary_max'), data.get('contract_type', ''),
                        data.get('experience_required', ''), data.get('category', ''),
                        data.get('technical_skills', ''), data['description'],
                        data.get('requirements_text', ''), data.get('benefits', ''),
                        request.user.id, timezone.now(),
                    ]
                )
                job_id = cursor.fetchone()[0]

            # Tạo embedding cho tin mới
            try:
                services.create_job_embedding(
                    job_id, data['job_title'], data['company_name'],
                    data['location'], data.get('technical_skills', ''),
                    data['description'], data.get('requirements_text', ''),
                    data.get('benefits', ''),
                )
                messages.success(request, 'Đã đăng tin tuyển dụng thành công!')
            except Exception:
                messages.warning(request,
                    'Tin đã được lưu nhưng chưa tạo được embedding. '
                    'Tin có thể chưa xuất hiện trong kết quả tìm kiếm vector.'
                )

            return redirect('job_detail', job_id=job_id)
    else:
        form = JobPostForm()
    return render(request, 'jobs/create.html', {'form': form})


@login_required
def edit_job(request, job_id):
    """Chỉnh sửa tin tuyển dụng do mình đăng."""
    job = services.get_job_detail(job_id)
    if job is None:
        messages.error(request, 'Không tìm thấy tin.')
        return redirect('my_jobs')
    if job.get('posted_by_id') != request.user.id:
        messages.error(request, 'Bạn không có quyền chỉnh sửa tin này.')
        return redirect('job_detail', job_id=job_id)

    if request.method == 'POST':
        form = JobPostForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE jobs SET job_title=%s, company_name=%s, location=%s, "
                    "salary=%s, salary_min=%s, salary_max=%s, contract_type=%s, "
                    "experience_required=%s, category=%s, technical_skills=%s, "
                    "description=%s, requirements_text=%s, benefits=%s "
                    "WHERE job_id=%s AND posted_by_id=%s",
                    [
                        data['job_title'], data['company_name'], data['location'],
                        data.get('salary', ''), data.get('salary_min'),
                        data.get('salary_max'), data.get('contract_type', ''),
                        data.get('experience_required', ''), data.get('category', ''),
                        data.get('technical_skills', ''), data['description'],
                        data.get('requirements_text', ''), data.get('benefits', ''),
                        job_id, request.user.id,
                    ]
                )
            # Cập nhật embedding
            try:
                services.create_job_embedding(
                    job_id, data['job_title'], data['company_name'],
                    data['location'], data.get('technical_skills', ''),
                    data['description'], data.get('requirements_text', ''),
                    data.get('benefits', ''),
                )
            except Exception:
                pass
            messages.success(request, 'Tin tuyển dụng đã được cập nhật.')
            return redirect('job_detail', job_id=job_id)
    else:
        form = JobPostForm(initial={
            'job_title': job.get('job_title', ''),
            'company_name': job.get('company_name', ''),
            'location': job.get('location', ''),
            'salary': job.get('salary', ''),
            'salary_min': job.get('salary_min'),
            'salary_max': job.get('salary_max'),
            'contract_type': job.get('contract_type', ''),
            'experience_required': job.get('experience_required', ''),
            'category': job.get('category', ''),
            'technical_skills': job.get('technical_skills', ''),
            'description': job.get('description', ''),
            'requirements_text': job.get('requirements_text', ''),
            'benefits': job.get('benefits', ''),
        })
    return render(request, 'jobs/edit.html', {'form': form, 'job': job})


@login_required
def delete_job(request, job_id):
    """Xóa tin tuyển dụng do mình đăng."""
    if request.method == 'POST':
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM jobs WHERE job_id = %s AND posted_by_id = %s",
                [job_id, request.user.id]
            )
            if cursor.rowcount:
                messages.success(request, 'Đã xóa tin tuyển dụng.')
            else:
                messages.error(request, 'Không thể xóa tin này.')
    return redirect('my_jobs')


@login_required
def my_jobs(request):
    """Quản lý tin tuyển dụng đã đăng."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT job_id, job_title, location, salary, company_name, created_at "
            "FROM jobs WHERE posted_by_id = %s ORDER BY job_id DESC",
            [request.user.id]
        )
        columns = [col.name for col in cursor.description]
        jobs = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return render(request, 'jobs/my_jobs.html', {'jobs': jobs})


# ---------- Lưu công việc yêu thích ----------
@login_required
def toggle_save_job(request, job_id):
    """Lưu/bỏ lưu tin tuyển dụng yêu thích."""
    if request.method == 'POST':
        saved, created = SavedJob.objects.get_or_create(
            user=request.user, job_id=job_id
        )
        if not created:
            saved.delete()
            messages.info(request, 'Đã bỏ lưu tin tuyển dụng.')
        else:
            messages.success(request, 'Đã lưu tin tuyển dụng.')
    return redirect(request.META.get('HTTP_REFERER', 'job_search'))


@login_required
def saved_jobs(request):
    """Danh sách tin tuyển dụng đã lưu."""
    saved_list = SavedJob.objects.filter(user=request.user).select_related('job')
    return render(request, 'jobs/saved.html', {'saved_list': saved_list})


# ---------- Chức năng 3: Candidate Search ----------
@login_required
def candidate_search(request):
    """Tìm kiếm ứng viên phù hợp với tin tuyển dụng."""
    # Chỉ hiển thị tin do user đăng
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT job_id, job_title, location, salary "
            "FROM jobs WHERE posted_by_id = %s ORDER BY job_id DESC",
            [request.user.id]
        )
        columns = [col.name for col in cursor.description]
        my_jobs = [dict(zip(columns, row)) for row in cursor.fetchall()]

    # Cũng hiển thị tất cả tin cho demo
    all_job_options = services.get_job_options(limit=500)

    results = None
    selected_job = None
    elapsed_ms = 0

    job_id = request.GET.get('job_id')
    location = request.GET.get('location', '')
    num_results = int(request.GET.get('num_results', 10))

    if job_id:
        job_id = int(job_id)
        selected_job = services.get_job_detail(job_id)
        start = time.perf_counter()
        try:
            results = services.find_candidates_for_job(
                job_id, k=num_results, location=location or None
            )
            elapsed_ms = (time.perf_counter() - start) * 1000
        except Exception as e:
            messages.error(request, f'Lỗi: {str(e)}')

    return render(request, 'jobs/candidates.html', {
        'my_jobs': my_jobs,
        'all_job_options': all_job_options,
        'results': results,
        'selected_job': selected_job,
        'elapsed_ms': elapsed_ms,
        'selected_id': job_id,
        'location': location,
    })
