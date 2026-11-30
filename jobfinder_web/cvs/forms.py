"""Forms cho app cvs."""
from django import forms
from cvs.models import UserCV

BASE_CSS = 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500'
TEXTAREA_CSS = BASE_CSS + ' resize-y'

class CVUploadForm(forms.Form):
    """Form tải lên file CV (PDF / DOCX)."""
    title = forms.CharField(
        label='Tên CV gợi nhớ',
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': BASE_CSS,
            'placeholder': 'VD: CV Lập trình viên Python - Nguyễn Văn A'
        })
    )
    file = forms.FileField(
        label='File CV (.pdf, .docx)',
        widget=forms.FileInput(attrs={
            'class': 'w-full text-sm text-gray-500 file:mr-4 file:py-2.5 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-emerald-50 file:text-emerald-700 hover:file:bg-emerald-100 cursor-pointer',
            'accept': '.pdf,.docx'
        })
    )
    is_public = forms.BooleanField(
        label='Cho phép nhà tuyển dụng tìm thấy CV này khi tìm kiếm ứng viên',
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={
            'class': 'h-4 w-4 text-emerald-600 focus:ring-emerald-500 border-gray-300 rounded'
        })
    )

    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            ext = file.name.split('.')[-1].lower()
            if ext not in ['pdf', 'docx']:
                raise forms.ValidationError('Chỉ chấp nhận file định dạng PDF hoặc DOCX.')
            if file.size > 10 * 1024 * 1024:
                raise forms.ValidationError('Kích thước file không được vượt quá 10MB.')
        return file


class CVReviewForm(forms.ModelForm):
    """Form kiểm tra và chỉnh sửa thông tin trích xuất từ CV trước khi xác nhận."""
    class Meta:
        model = UserCV
        fields = [
            'title', 'full_name', 'skills', 'education',
            'experience', 'projects', 'certificates', 'is_public'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': BASE_CSS}),
            'full_name': forms.TextInput(attrs={'class': BASE_CSS, 'placeholder': 'Họ và tên'}),
            'skills': forms.Textarea(attrs={'class': TEXTAREA_CSS, 'rows': 3, 'placeholder': 'Kỹ năng chuyên môn, kỹ năng mềm...'}),
            'education': forms.Textarea(attrs={'class': TEXTAREA_CSS, 'rows': 3, 'placeholder': 'Trường học, bằng cấp, ngành học...'}),
            'experience': forms.Textarea(attrs={'class': TEXTAREA_CSS, 'rows': 4, 'placeholder': 'Các vị trí, công ty và thời gian đã làm việc...'}),
            'projects': forms.Textarea(attrs={'class': TEXTAREA_CSS, 'rows': 3, 'placeholder': 'Dự án nổi bật đã thực hiện...'}),
            'certificates': forms.Textarea(attrs={'class': TEXTAREA_CSS, 'rows': 2, 'placeholder': 'Chứng chỉ nghề nghiệp, ngoại ngữ...'}),
            'is_public': forms.CheckboxInput(attrs={'class': 'h-4 w-4 text-emerald-600 focus:ring-emerald-500 border-gray-300 rounded'}),
        }
