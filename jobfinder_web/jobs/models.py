"""
Models cho app jobs.

Bảng `jobs` hiện tại được giữ nguyên dữ liệu và schema gốc.
Thêm 2 cột mới (posted_by_id, company_name) qua migration RunSQL an toàn.
Tin do người dùng đăng sẽ cùng bảng → tham gia tìm kiếm vector tự động.
"""
from django.conf import settings
from django.db import models


class Job(models.Model):
    """
    Mapping tới bảng jobs hiện tại trong PostgreSQL.
    managed = False → Django không tự ý thay đổi schema.
    Các cột mới (posted_by_id, company_name) được thêm qua RunSQL migration.
    """
    job_id = models.AutoField(primary_key=True)
    job_title = models.TextField()
    location = models.TextField(null=True, blank=True)
    category = models.TextField(null=True, blank=True)
    experience_required = models.TextField(null=True, blank=True)
    contract_type = models.TextField(null=True, blank=True)
    salary = models.TextField(null=True, blank=True)
    salary_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_avg = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    qualifications = models.TextField(null=True, blank=True)
    technical_skills = models.TextField(null=True, blank=True)
    soft_skills = models.TextField(null=True, blank=True)
    benefits = models.TextField(null=True, blank=True)
    description = models.TextField()
    requirements_text = models.TextField(null=True, blank=True)
    # embedding: vector(384) - không map trong ORM, dùng raw SQL
    # Cột mới - thêm qua RunSQL migration
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='posted_jobs',
        db_column='posted_by_id',
    )
    company_name = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'jobs'
        ordering = ['-job_id']
        verbose_name = 'Tin tuyển dụng'
        verbose_name_plural = 'Tin tuyển dụng'

    def __str__(self):
        return self.job_title or f"Job #{self.job_id}"


class SavedJob(models.Model):
    """Tin tuyển dụng đã lưu (yêu thích) của người dùng."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_jobs'
    )
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='saved_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'saved_jobs'
        unique_together = ('user', 'job')
        ordering = ['-created_at']
        verbose_name = 'Công việc đã lưu'
        verbose_name_plural = 'Công việc đã lưu'

    def __str__(self):
        return f"{self.user.username} - {self.job.job_title}"
