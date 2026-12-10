from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage


def paginate(objects_list, request, per_page=5):
    paginator = Paginator(objects_list, per_page)
    try:
        return paginator.page(request.GET.get('page', 1))
    except PageNotAnInteger:
        return paginator.page(1)
    except EmptyPage:
        return paginator.page(paginator.num_pages)


def attach_votes(user, objects, like_model, field):
    """Проставляет каждому объекту .user_vote (1, -1 или 0), чтобы в шаблоне
    блокировать кнопки тем, кто уже голосовал."""
    objects = list(objects)
    votes = {}
    if user.is_authenticated and objects:
        votes = dict(
            like_model.objects.filter(user__user=user, **{f'{field}__in': [o.id for o in objects]})
            .values_list(f'{field}_id', 'value')
        )
    for obj in objects:
        obj.user_vote = votes.get(obj.id, 0)
    return objects
