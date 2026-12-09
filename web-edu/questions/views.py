from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage
from django.shortcuts import render, get_object_or_404

from .models import Question, Answer, Tag


def paginate(objects_list, request, per_page=5):
    paginator = Paginator(objects_list, per_page)
    try:
        return paginator.page(request.GET.get('page', 1))
    except PageNotAnInteger:
        return paginator.page(1)
    except EmptyPage:
        return paginator.page(paginator.num_pages)


def base(request):
    page_obj = paginate(Question.objects.new(), request)
    return render(request, 'questions/base.html',
                  {'questions': page_obj.object_list, 'page_obj': page_obj})


def hot(request):
    page_obj = paginate(Question.objects.best(), request)
    return render(request, 'questions/hot.html',
                  {'hot_questions': page_obj.object_list, 'page_obj': page_obj})


def ask(request):
    return render(request, 'questions/ask.html')


def index(request, question_id):
    question = get_object_or_404(Question.objects.with_related(), pk=question_id)
    page_obj = paginate(Answer.objects.for_question(question), request, per_page=4)
    return render(request, 'questions/index.html',
                  {'question': question, 'answers': page_obj.object_list, 'page_obj': page_obj})


def tags(request, tag):
    get_object_or_404(Tag, name=tag)
    page_obj = paginate(Question.objects.by_tag(tag), request)
    return render(request, 'questions/tags.html',
                  {'questions': page_obj.object_list, 'page_obj': page_obj, 'current_tag': tag})
