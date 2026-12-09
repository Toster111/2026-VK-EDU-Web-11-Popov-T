# questions/context_processors.py
from django.core.cache import cache
from django.db.models import Count

from core.models import Profile
from .models import Tag


def global_sidebar_data(request):
    def popular_tags():
        return list(Tag.objects.order_by('-popularity')[:10])

    def best_members():
        return list(
            Profile.objects.select_related('user')
            .annotate(answers_total=Count('answers'))
            .order_by('-answers_total')[:5]
        )

    return {
        'popular_tags': cache.get_or_set('popular_tags', popular_tags, 300),
        'best_members': cache.get_or_set('best_members', best_members, 300),
    }
