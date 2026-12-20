from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Profile
from .utils import safe_redirect_url
from .validators import validate_avatar_extension, validate_avatar_size


def style_fields(form):
    for field in form.fields.values():
        if not field.widget.is_hidden:
            field.widget.attrs.setdefault('class', 'form-control')


class LoginForm(AuthenticationForm):
    next = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Логин'
        self.fields['password'].label = 'Пароль'
        style_fields(self)

    def clean_next(self):
        # защита от open redirect: чужие адреса превращаются в пустую строку
        url = self.cleaned_data.get('next', '')
        if url == safe_redirect_url(self.request, url, default='base'):
            return url
        return ''


class SignupForm(forms.ModelForm):
    password = forms.CharField(label='Пароль', widget=forms.PasswordInput)
    password_confirm = forms.CharField(label='Повторите пароль', widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name')
        labels = {'username': 'Логин', 'email': 'Email', 'first_name': 'Имя'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True
        self.fields['first_name'].required = True
        style_fields(self)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('Пользователь с таким email уже зарегистрирован.')
        return email

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        confirm = cleaned.get('password_confirm')
        if password and confirm and password != confirm:
            self.add_error('password_confirm', 'Пароли не совпадают.')
        elif password:
            candidate = User(username=cleaned.get('username', ''),
                             email=cleaned.get('email', ''),
                             first_name=cleaned.get('first_name', ''))
            try:
                # проверка валидаторами из AUTH_PASSWORD_VALIDATORS
                password_validation.validate_password(password, user=candidate)
            except ValidationError as e:
                self.add_error('password', e)
        return cleaned

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        user.save()
        Profile.objects.create(user=user)
        return user


class ProfileForm(forms.ModelForm):
    avatar = forms.ImageField(
        label='Аватар', required=False, widget=forms.FileInput,
        validators=[validate_avatar_extension, validate_avatar_size],
        help_text='JPG, PNG, GIF или WEBP, не больше 2 МБ.',
    )

    class Meta:
        model = User
        fields = ('username', 'email')
        labels = {'username': 'Ник', 'email': 'Email'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True
        style_fields(self)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError('Этот email уже занят.')
        return email

    @transaction.atomic
    def save(self, commit=True):
        user = super().save()
        avatar = self.cleaned_data.get('avatar')
        if avatar:
            profile, _ = Profile.objects.get_or_create(user=user)
            old_name = profile.avatar.name
            profile.avatar = avatar
            profile.save()
            if old_name:
                profile.avatar.storage.delete(old_name)  # старый файл не копим
        return user
