"""Forms cho app jobs."""
from django import forms

BASE_CSS = 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500'
TEXTAREA_CSS = BASE_CSS + ' resize-y'


class JobPostForm(forms.Form):
    """Form đăng tin tuyển dụng."""
    job_title = forms.CharField(
        label='Tên công việc', max_length=300,
        widget=forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'VD: Lập trình viên Python'})
    )
    company_name = forms.CharField(
        label='Tên công ty', max_length=200,
        widget=forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'VD: Công ty ABC'})
    )
    location = forms.CharField(
        label='Địa điểm', max_length=200,
        widget=forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'VD: Hà Nội, Hồ Chí Minh'})
    )
    salary = forms.CharField(
        label='Mức lương', max_length=200, required=False,
        widget=forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'VD: 15-25 triệu/tháng'})
    )
    salary_min = forms.DecimalField(
        label='Lương tối thiểu (triệu)', required=False, min_value=0,
        widget=forms.NumberInput(attrs={'class': BASE_CSS, 'placeholder': '15'})
    )
    salary_max = forms.DecimalField(
        label='Lương tối đa (triệu)', required=False, min_value=0,
        widget=forms.NumberInput(attrs={'class': BASE_CSS, 'placeholder': '25'})
    )
    contract_type = forms.ChoiceField(
        label='Hình thức làm việc', required=False,
        choices=[
            ('', 'Chọn hình thức'),
            ('Toàn thời gian', 'Toàn thời gian'),
            ('Bán thời gian', 'Bán thời gian'),
            ('Thực tập', 'Thực tập'),
            ('Hợp đồng', 'Hợp đồng'),
            ('Freelance', 'Freelance'),
            ('Remote', 'Remote'),
        ],
        widget=forms.Select(attrs={'class': BASE_CSS})
    )
    experience_required = forms.CharField(
        label='Kinh nghiệm yêu cầu', max_length=200, required=False,
        widget=forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'VD: 2-3 năm'})
    )
    category = forms.CharField(
        label='Ngành nghề', max_length=200, required=False,
        widget=forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'VD: Công nghệ thông tin'})
    )
    technical_skills = forms.CharField(
        label='Kỹ năng yêu cầu', required=False,
        widget=forms.Textarea(attrs={
            'class': TEXTAREA_CSS, 'rows': 3,
            'placeholder': 'VD: Python, Django, PostgreSQL, Git'
        })
    )
    description = forms.CharField(
        label='Mô tả công việc',
        widget=forms.Textarea(attrs={
            'class': TEXTAREA_CSS, 'rows': 5,
            'placeholder': 'Mô tả chi tiết về công việc, trách nhiệm...'
        })
    )
    requirements_text = forms.CharField(
        label='Yêu cầu ứng viên', required=False,
        widget=forms.Textarea(attrs={
            'class': TEXTAREA_CSS, 'rows': 4,
            'placeholder': 'Yêu cầu về trình độ, kinh nghiệm, kỹ năng...'
        })
    )
    benefits = forms.CharField(
        label='Quyền lợi', required=False,
        widget=forms.Textarea(attrs={
            'class': TEXTAREA_CSS, 'rows': 3,
            'placeholder': 'Lương, thưởng, bảo hiểm, nghỉ phép...'
        })
    )


class JobSearchForm(forms.Form):
    """Form tìm kiếm việc làm."""
    query = forms.CharField(
        label='Tìm kiếm', max_length=500,
        widget=forms.TextInput(attrs={
            'class': BASE_CSS,
            'placeholder': 'VD: Kế toán tổng hợp, thành thạo Excel',
        })
    )
    location = forms.CharField(
        label='Địa điểm', max_length=200, required=False,
        widget=forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'VD: Hà Nội'})
    )
    min_salary = forms.DecimalField(
        label='Lương tối thiểu (triệu)', required=False, min_value=0,
        widget=forms.NumberInput(attrs={'class': BASE_CSS, 'placeholder': '0'})
    )
    num_results = forms.IntegerField(
        label='Số kết quả', required=False, min_value=3, max_value=30, initial=10,
        widget=forms.NumberInput(attrs={'class': BASE_CSS})
    )
