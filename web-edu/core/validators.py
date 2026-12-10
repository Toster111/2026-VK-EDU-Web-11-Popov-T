from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

AVATAR_MAX_SIZE = 2 * 1024 * 1024  # 2 МБ

validate_avatar_extension = FileExtensionValidator(['jpg', 'jpeg', 'png', 'gif', 'webp'])


def validate_avatar_size(file):
    if file.size > AVATAR_MAX_SIZE:
        raise ValidationError('Файл слишком большой: максимум 2 МБ.')
