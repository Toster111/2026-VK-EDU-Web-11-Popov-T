import os
import uuid

from django.contrib.auth.models import User
from django.db import models
from django.templatetags.static import static

from .validators import validate_avatar_extension, validate_avatar_size


def avatar_upload_to(instance, filename):
    # имя файла генерируется, угадать путь нельзя
    ext = os.path.splitext(filename)[1].lower()
    return f'avatars/{uuid.uuid4().hex}{ext}'


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE,
                                related_name='profile', verbose_name='Пользователь')
    avatar = models.ImageField('Аватар', upload_to=avatar_upload_to, blank=True, null=True,
                               validators=[validate_avatar_extension, validate_avatar_size])

    class Meta:
        verbose_name = 'Профиль'
        verbose_name_plural = 'Профили'

    def __str__(self):
        return self.user.username

    @property
    def avatar_url(self):
        if self.avatar:
            return self.avatar.url          # строится из MEDIA_URL
        return static('img/default-avatar.png')  # запасная картинка, если аватарки нет
