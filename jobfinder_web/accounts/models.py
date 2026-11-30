"""Models cho app accounts - Thông tin mở rộng của người dùng."""
from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    """Thông tin bổ sung cho tài khoản người dùng."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile'
    )
    phone = models.CharField('Số điện thoại', max_length=20, blank=True)
    bio = models.TextField('Giới thiệu bản thân', blank=True)
    location = models.CharField('Địa điểm', max_length=200, blank=True)
    company_name = models.CharField('Tên công ty', max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_profiles'
        verbose_name = 'Hồ sơ người dùng'
        verbose_name_plural = 'Hồ sơ người dùng'

    def __str__(self):
        return f"Profile: {self.user.username}"
