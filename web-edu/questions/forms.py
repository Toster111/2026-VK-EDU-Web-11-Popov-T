from django import forms
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError  # noqa: F401
from django.db import transaction
from django.db.models import F

from .models import Question, Answer, Tag

from .validators import validate_tag_name

MAX_TAGS = 3


class QuestionForm(forms.ModelForm):
    tags = forms.CharField(
        label='Теги', max_length=200,
        help_text=f'До {MAX_TAGS} тегов через запятую',
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = Question
        fields = ('header', 'text')
        labels = {'header': 'Заголовок', 'text': 'Текст вопроса'}
        widgets = {
            'header': forms.TextInput(attrs={'class': 'form-control'}),
            'text': forms.Textarea(attrs={'class': 'form-control', 'rows': 8}),
        }

    def __init__(self, *args, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.author = author

    def clean_header(self):
        header = self.cleaned_data['header'].strip()
        if len(header) < 5:
            raise ValidationError('Заголовок слишком короткий (минимум 5 символов).')
        return header

    def clean_text(self):
        text = self.cleaned_data['text'].strip()
        if len(text) < 10:
            raise ValidationError('Опишите вопрос подробнее (минимум 10 символов).')
        return text

    def clean_tags(self):
        names = []
        for part in self.cleaned_data['tags'].split(','):
            name = part.strip()
            if not name:
                continue
            try:
                validate_tag_name(name)
            except ValidationError as error:
                raise ValidationError(f'Тег «{name}»: {error.messages[0]}')
            if name.lower() not in [n.lower() for n in names]:
                names.append(name)
        if not names:
            raise ValidationError('Укажите хотя бы один тег.')
        if len(names) > MAX_TAGS:
            raise ValidationError(f'Не больше {MAX_TAGS} тегов.')
        return names

    @transaction.atomic
    def save(self, commit=True):
        question = super().save(commit=False)
        question.author = self.author
        question.save()
        tags = []
        for name in self.cleaned_data['tags']:
            tag = Tag.objects.filter(name__iexact=name).first()
            if tag is None:
                tag, _ = Tag.objects.get_or_create(name=name)
            tags.append(tag)
        question.tags.set(tags)
        Tag.objects.filter(pk__in=[t.pk for t in tags]).update(popularity=F('popularity') + 1)
        return question


class AnswerForm(forms.ModelForm):
    class Meta:
        model = Answer
        fields = ('content',)
        labels = {'content': 'Ваш ответ'}
        widgets = {'content': forms.Textarea(attrs={
            'class': 'form-control', 'rows': 4, 'placeholder': 'Введите текст ответа'})}

    def __init__(self, *args, question=None, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question
        self.author = author

    def clean_content(self):
        content = self.cleaned_data['content'].strip()
        if len(content) < 3:
            raise ValidationError('Ответ слишком короткий.')
        return content

    @transaction.atomic
    def save(self, commit=True):
        answer = super().save(commit=False)
        answer.question = self.question
        answer.author = self.author
        answer.save()
        Question.objects.filter(pk=self.question.pk).update(answers_count=F('answers_count') + 1)
        return answer


class VoteForm(forms.Form):
    """Валидация AJAX-запроса лайка/дизлайка."""
    model = None
    id = forms.IntegerField(min_value=1)
    type = forms.ChoiceField(choices=[('like', 'like'), ('dislike', 'dislike')])

    def clean_id(self):
        try:
            self.obj = self.model.objects.get(pk=self.cleaned_data['id'])
        except self.model.DoesNotExist:
            raise ValidationError('Объект не найден.', code='not_found')
        return self.cleaned_data['id']

    @property
    def value(self):
        return 1 if self.cleaned_data['type'] == 'like' else -1


class QuestionVoteForm(VoteForm):
    model = Question


class AnswerVoteForm(VoteForm):
    model = Answer


class CorrectAnswerForm(forms.Form):
    """Валидация AJAX-запроса «правильный ответ»."""
    question_id = forms.IntegerField(min_value=1)
    answer_id = forms.IntegerField(min_value=1)
    is_correct = forms.BooleanField(required=False)  # 'true' / 'false': желаемое состояние

    def __init__(self, *args, profile, **kwargs):
        super().__init__(*args, **kwargs)
        self.profile = profile

    def clean(self):
        cleaned = super().clean()
        question_id = cleaned.get('question_id')
        answer_id = cleaned.get('answer_id')
        if question_id is None or answer_id is None:
            return cleaned
        try:
            self.question = Question.objects.get(pk=question_id)
            self.answer = Answer.objects.get(pk=answer_id, question_id=question_id)
        except (Question.DoesNotExist, Answer.DoesNotExist):
            raise ValidationError('Вопрос или ответ не найден.', code='not_found')
        if self.question.author_id != self.profile.id:
            raise ValidationError('Отметить правильный ответ может только автор вопроса.',
                                  code='forbidden')
        return cleaned

    def save(self):
        """Выставляет желаемое состояние. Правильный ответ у вопроса не больше одного."""
        wanted = self.cleaned_data['is_correct']
        with transaction.atomic():
            # блокировка вопроса: параллельные запросы по одному вопросу идут по очереди
            Question.objects.select_for_update().get(pk=self.question.pk)
            if wanted:
                Answer.objects.filter(question_id=self.question.pk, is_correct=True) \
                    .exclude(pk=self.answer.pk).update(is_correct=False)
            Answer.objects.filter(pk=self.answer.pk).update(is_correct=wanted)
        return wanted
