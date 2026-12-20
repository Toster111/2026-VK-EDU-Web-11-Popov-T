import re

from django.core.exceptions import ValidationError

TAG_RE = re.compile(r'[\w+#.\-]+')


def validate_tag_name(value):
    if len(value) > 50:
        raise ValidationError('Тег не может быть длиннее 50 символов.')
    if not TAG_RE.fullmatch(value) or set(value) <= {'.'}:
        raise ValidationError('Допустимы буквы, цифры и символы _ + # . - (без пробелов и «/»).')
