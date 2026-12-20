from django.db import models, transaction
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone

from core.models import Profile

from .validators import validate_tag_name

QUESTIONS_PER_PAGE = 20
ANSWERS_PER_PAGE = 30

class VotableMixin:
    @transaction.atomic
    def vote(self, profile, value):
        """Ставит, меняет или снимает голос. Возвращает (рейтинг, оценка пользователя: 1, -1 или 0)."""
        model = type(self)
        model._default_manager.select_for_update().get(pk=self.pk)  # блокировка строки объекта

        like = self.likes.filter(user=profile).first()
        if like is None:
            self.likes.create(user=profile, value=value)
            delta, current = value, value
        elif like.value == value:
            like.delete()                      # тот же голос второй раз: отмена
            delta, current = -value, 0
        else:
            like.value = value                 # противоположный голос: смена
            like.save(update_fields=['value'])
            delta, current = 2 * value, value

        model._default_manager.filter(pk=self.pk).update(rating=F('rating') + delta)
        self.refresh_from_db(fields=['rating'])
        return self.rating, current

class Tag(models.Model):
    name = models.CharField('Название', max_length=50, unique=True, validators=[validate_tag_name])
    popularity = models.PositiveIntegerField('Популярность', default=0, db_index=True)

    class Meta:
        verbose_name = 'Тег'
        verbose_name_plural = 'Теги'

    def __str__(self):
        return self.name


class QuestionManager(models.Manager):
    def with_related(self):
        return self.select_related('author__user').prefetch_related('tags')

    def new(self):
        return self.with_related().order_by('-date', '-id')

    def best(self):
        return self.with_related().order_by('-rating', '-id')

    def by_tag(self, tag_name):
        return self.with_related().filter(tags__name=tag_name).order_by('-rating', '-id')


class Question(VotableMixin, models.Model):
    header = models.CharField('Заголовок', max_length=255)
    text = models.TextField('Текст')
    author = models.ForeignKey(Profile, on_delete=models.CASCADE,
                               related_name='questions', verbose_name='Автор')
    tags = models.ManyToManyField(Tag, related_name='questions', blank=True, verbose_name='Теги')
    date = models.DateTimeField('Дата создания', default=timezone.now, db_index=True)
    rating = models.IntegerField('Рейтинг', default=0, db_index=True)
    answers_count = models.PositiveIntegerField('Количество ответов', default=0)

    objects = QuestionManager()

    class Meta:
        verbose_name = 'Вопрос'
        verbose_name_plural = 'Вопросы'

    def __str__(self):
        return self.header

    def get_absolute_url(self):
        return reverse('index', args=[self.pk])


class AnswerManager(models.Manager):
    def for_question(self, question):
        return (self.select_related('author__user')
                .filter(question=question)
                .order_by('-is_correct', '-rating', 'id'))

    def page_of(self, answer, per_page=ANSWERS_PER_PAGE):
        """Номер страницы, на которой ответ стоит при порядке for_question()."""
        before = Q(is_correct=answer.is_correct) & (
            Q(rating__gt=answer.rating) | Q(rating=answer.rating, id__lt=answer.id))
        if not answer.is_correct:
            before |= Q(is_correct=True)   # все правильные ответы стоят выше неправильного
        position = self.filter(question_id=answer.question_id).filter(before).count()
        return position // per_page + 1


class Answer(VotableMixin, models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE,
                                 related_name='answers', verbose_name='Вопрос')
    author = models.ForeignKey(Profile, on_delete=models.CASCADE,
                               related_name='answers', verbose_name='Автор')
    content = models.TextField('Текст ответа')
    date = models.DateTimeField('Дата', default=timezone.now)
    rating = models.IntegerField('Рейтинг', default=0, db_index=True)
    is_correct = models.BooleanField('Правильный', default=False)

    objects = AnswerManager()

    class Meta:
        verbose_name = 'Ответ'
        verbose_name_plural = 'Ответы'
        constraints = [
            models.UniqueConstraint(
                fields=['question'], condition=Q(is_correct=True),
                name='unique_correct_answer_per_question'),
        ]

    def __str__(self):
        return f'Ответ #{self.pk} на вопрос #{self.question_id}'


VOTE_CHOICES = [(1, 'Лайк'), (-1, 'Дизлайк')]


class QuestionLike(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, verbose_name='Пользователь')
    question = models.ForeignKey(Question, on_delete=models.CASCADE,
                                 related_name='likes', verbose_name='Вопрос')
    value = models.SmallIntegerField('Оценка', choices=VOTE_CHOICES, default=1)

    class Meta:
        unique_together = ('user', 'question')
        verbose_name = 'Лайк вопроса'
        verbose_name_plural = 'Лайки вопросов'


class AnswerLike(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, verbose_name='Пользователь')
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE,
                               related_name='likes', verbose_name='Ответ')
    value = models.SmallIntegerField('Оценка', choices=VOTE_CHOICES, default=1)

    class Meta:
        unique_together = ('user', 'answer')
        verbose_name = 'Лайк ответа'
        verbose_name_plural = 'Лайки ответов'
