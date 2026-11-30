"""
Models cho app cvs - Quản lý CV người dùng.

Bảng user_cvs riêng biệt với bảng candidates (CV giả lập) hiện tại.
Khi tìm ứng viên, hệ thống sẽ truy vấn cả hai bảng.
"""
from django.conf import settings
from django.db import models


class UserCV(models.Model):
    """CV do người dùng tải lên."""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cvs'
    )
    title = models.CharField('Tên CV', max_length=200,
                             help_text='Ví dụ: CV Lập trình viên Python')
    file = models.FileField('File CV', upload_to='cvs/%Y/%m/')
    file_type = models.CharField(max_length=10)  # pdf, docx

    # Text trích xuất từ file
    raw_text = models.TextField('Nội dung trích xuất', blank=True)

    # Thông tin phân tích
    full_name = models.CharField('Họ tên', max_length=200, blank=True)
    skills = models.TextField('Kỹ năng', blank=True)
    education = models.TextField('Học vấn', blank=True)
    experience = models.TextField('Kinh nghiệm', blank=True)
    projects = models.TextField('Dự án', blank=True)
    certificates = models.TextField('Chứng chỉ', blank=True)

    # Text chuẩn hóa dùng để tạo embedding
    cv_text = models.TextField('Nội dung chuẩn hóa', blank=True)

    # Quyền riêng tư: cho phép NTD tìm thấy CV này không
    is_public = models.BooleanField('Cho phép tìm kiếm', default=False,
                                    help_text='Nhà tuyển dụng có thể tìm thấy CV này')

    # embedding: vector(384) - dùng raw SQL
    is_confirmed = models.BooleanField('Đã xác nhận', default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_cvs'
        ordering = ['-updated_at']
        verbose_name = 'CV người dùng'
        verbose_name_plural = 'CV người dùng'

    def __str__(self):
        return f"{self.title} - {self.user.username}"
