from django.contrib import auth, messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, SignupForm, ProfileForm
from .utils import safe_redirect_url


def login(request):
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            auth.login(request, form.get_user())
            return redirect(form.cleaned_data['next'] or 'base')
    else:
        form = LoginForm(request, initial={'next': request.GET.get('next', '')})
    return render(request, 'core/login.html', {'form': form})


def signup(request):
    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            auth.login(request, user)
            return redirect('base')
    else:
        form = SignupForm()
    return render(request, 'core/signup.html', {'form': form})


@login_required
def profile(request):
    # свежий объект, чтобы невалидные данные формы не попали в шапку сайта
    user = User.objects.get(pk=request.user.pk)
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль сохранён.')
            return redirect('profile')
    else:
        form = ProfileForm(instance=user)
    return render(request, 'core/profile.html', {'form': form})


@require_POST
def logout(request):
    auth.logout(request)
    return redirect(safe_redirect_url(request, request.POST.get('next'), default='base'))
