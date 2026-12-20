from celery import shared_task
from django.core.cache import cache

from .services import (calc_popular_tags, calc_best_members,
                       POPULAR_TAGS_KEY, BEST_MEMBERS_KEY, CACHE_TIMEOUT)


@shared_task
def update_popular_tags():
    data = calc_popular_tags()
    cache.set(POPULAR_TAGS_KEY, data, CACHE_TIMEOUT)
    return len(data)


@shared_task
def update_best_members():
    data = calc_best_members()
    cache.set(BEST_MEMBERS_KEY, data, CACHE_TIMEOUT)
    return len(data)
