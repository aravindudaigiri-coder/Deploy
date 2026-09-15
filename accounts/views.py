from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import get_user_model
from django.contrib import messages
from .forms import CustomUserCreationForm

User = get_user_model()

def signup_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = CustomUserCreationForm()
    return render(request, 'signup.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('home')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})

def forgot_password_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            messages.error(request, 'Username not found.')
            return render(request, 'forgot_password.html')

        if not new_password:
            messages.error(request, 'Please enter a new password.')
            return render(request, 'forgot_password.html')

        if new_password != confirm_password:
            messages.error(request, 'The passwords do not match.')
            return render(request, 'forgot_password.html')

        if len(new_password) < 4:
            messages.error(request, 'Password must contain at least 4 characters.')
            return render(request, 'forgot_password.html')

        user.set_password(new_password)
        user.save()
        messages.success(request, 'Your password has been changed successfully. You can now login.')
        return redirect('login')

    return render(request, 'forgot_password.html')

def logout_view(request):
    logout(request)
    return redirect('home')