"""Views cho app accounts."""
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render

from accounts.forms import ProfileForm, RegisterForm
from accounts.models import UserProfile


def register_view(request):
    """Đăng ký tài khoản mới."""
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Chào mừng {user.get_full_name()}! Tài khoản đã được tạo.')
            return redirect('home')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    """Đăng nhập."""
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Chào mừng {user.get_full_name()}!')
            next_url = request.GET.get('next', 'home')
            return redirect(next_url)
    else:
        form = AuthenticationForm()
    # Thêm Tailwind CSS classes
    base_css = 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500'
    form.fields['username'].widget.attrs.update({'class': base_css, 'placeholder': 'Tên đăng nhập'})
    form.fields['password'].widget.attrs.update({'class': base_css, 'placeholder': 'Mật khẩu'})
    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    """Đăng xuất."""
    logout(request)
    messages.info(request, 'Đã đăng xuất.')
    return redirect('home')


@login_required
def profile_view(request):
    """Xem và chỉnh sửa hồ sơ cá nhân."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            # Cập nhật User model
            request.user.first_name = form.cleaned_data['first_name']
            request.user.last_name = form.cleaned_data['last_name']
            request.user.email = form.cleaned_data['email']
            request.user.save()
            messages.success(request, 'Hồ sơ đã được cập nhật.')
            return redirect('profile')
    else:
        form = ProfileForm(instance=profile, user=request.user)
    return render(request, 'accounts/profile.html', {'form': form, 'profile': profile})
