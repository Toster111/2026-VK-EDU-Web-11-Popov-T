from django.contrib import auth
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.models import Profile

User = auth.get_user_model()

class Defaul_Model(models.Model):
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True)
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


class Question(Defaul_Model):
    author = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='questions')
    header = models.CharField(max_length=255)
    text = models.TextField()
    tags = models.ManyToManyField(Tag, related_name='questions') # Сама создаст Question_Tag
    rating = models.IntegerField(default=0)
    answers_count = models.IntegerField(default=0)
    views = models.IntegerField(default=0)

    objects = QuestionManager()

    class Meta:
        verbose_name = 'Вопрос'
        verbose_name_plural = 'Вопросы'

    def __str__(self):
        return self.header

    def get_absolute_url(self):
        return reverse('question', args=[self.pk])  # поставь имя своего url

class AnswerManager(models.Manager):
    def for_question(self, question):
        return (self.select_related('author__user')
                .filter(question=question)
                .order_by('-is_correct', '-rating', 'id'))

class Answer(Defaul_Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    author = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='answers')
    content = models.TextField()
    rating = models.IntegerField(default=0)
    is_correct = models.BooleanField(default=False)

    objects = AnswerManager()

    class Meta:
        verbose_name = 'Ответ'
        verbose_name_plural = 'Ответы'

    def __str__(self):
        return f'Ответ #{self.pk} на вопрос #{self.question_id}'

class AnswerLike(models.Model):
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(Profile, on_delete=models.CASCADE)
    value = models.SmallIntegerField() # 1 или -1

    class Meta:
        unique_together = ('answer', 'user')

        verbose_name = 'Лайк ответа'
        verbose_name_plural = 'Лайки ответов'

class QuestionLike(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(Profile, on_delete=models.CASCADE)
    value = models.SmallIntegerField() # 1 или -1

    class Meta:
        unique_together = ('question', 'user') # Юзер может лайкнуть вопрос только 1 раз

        verbose_name = 'Лайк вопроса'
        verbose_name_plural = 'Лайки вопросов'
