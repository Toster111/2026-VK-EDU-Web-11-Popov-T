from collections import Counter
from datetime import timedelta
from itertools import chain

from django.core.cache import cache
from django.db.models import Count, Sum
from django.utils import timezone

from core.models import Profile
from .models import Tag, Question, Answer

POPULAR_TAGS_KEY = 'popular_tags'
BEST_MEMBERS_KEY = 'best_members'
CACHE_TIMEOUT = 60 * 60  # дольше периода пересчёта, чтобы кэш не пустел между запусками


def calc_popular_tags():
    """10 тегов с наибольшим числом вопросов за последние 3 месяца."""
    since = timezone.now() - timedelta(days=90)
    tags = (Tag.objects.filter(questions__date__gte=since)
            .annotate(num=Count('questions'))
            .order_by('-num')[:10])
    return [{'name': t.name, 'count': t.num} for t in tags]


def calc_best_members():
    """10 пользователей с наибольшей суммой рейтингов их вопросов и ответов за неделю."""
    since = timezone.now() - timedelta(days=7)
    questions = Question.objects.filter(date__gte=since).values('author').annotate(total=Sum('rating'))
    answers = Answer.objects.filter(date__gte=since).values('author').annotate(total=Sum('rating'))

    scores = Counter()
    for row in chain(questions, answers):
        scores[row['author']] += row['total']

    top_ids = [pid for pid, _ in scores.most_common(10)]
    profiles = Profile.objects.select_related('user').in_bulk(top_ids)
    # вложенный словарь, чтобы шаблон ({{ member.user.username }}) не менять
    return [{'user': {'username': profiles[pid].user.username}}
            for pid in top_ids if pid in profiles]


def get_popular_tags():
    data = cache.get(POPULAR_TAGS_KEY)
    if data is None:  # кэша нет: считаем из БД и кладём обратно
        data = calc_popular_tags()
        cache.set(POPULAR_TAGS_KEY, data, CACHE_TIMEOUT)
    return data


def get_best_members():
    data = cache.get(BEST_MEMBERS_KEY)
    if data is None:
        data = calc_best_members()
        cache.set(BEST_MEMBERS_KEY, data, CACHE_TIMEOUT)
    return data
