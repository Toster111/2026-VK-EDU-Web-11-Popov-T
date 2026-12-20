from core.utils import get_profile, login_required_message
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import NON_FIELD_ERRORS
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.utils import get_profile
from .forms import (QuestionForm, AnswerForm, QuestionVoteForm, AnswerVoteForm,
                    CorrectAnswerForm)
from .models import (Question, Answer, Tag, QuestionLike, AnswerLike, AlreadyVoted,
                     ANSWERS_PER_PAGE, QUESTIONS_PER_PAGE)
from .utils import paginate, attach_votes


def _questions_page(request, queryset):
    page_obj = paginate(queryset, request, per_page=QUESTIONS_PER_PAGE)
    questions = attach_votes(request.user, page_obj.object_list, QuestionLike, 'question')
    return questions, page_obj


def base(request):
    questions, page_obj = _questions_page(request, Question.objects.new())
    return render(request, 'questions/base.html', {'questions': questions, 'page_obj': page_obj})


def hot(request):
    questions, page_obj = _questions_page(request, Question.objects.best())
    return render(request, 'questions/hot.html', {'hot_questions': questions, 'page_obj': page_obj})


def tags(request, tag):
    get_object_or_404(Tag, name=tag)
    questions, page_obj = _questions_page(request, Question.objects.by_tag(tag))
    return render(request, 'questions/tags.html',
                  {'questions': questions, 'page_obj': page_obj, 'current_tag': tag})


@login_required_message('Только авторизованные пользователи могут создавать вопросы.')
def ask(request):
    profile = get_profile(request.user)
    if request.method == 'POST':
        form = QuestionForm(request.POST, author=profile)
        if form.is_valid():
            question = form.save()
            return redirect('index', question_id=question.id)
    else:
        form = QuestionForm(author=profile)
    return render(request, 'questions/ask.html', {'form': form})


def index(request, question_id):
    question = get_object_or_404(Question.objects.with_related(), pk=question_id)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        form = AnswerForm(request.POST, question=question, author=get_profile(request.user))
        if form.is_valid():
            answer = form.save()
            page = Answer.objects.page_of(answer)
            url = reverse('index', args=[question.id])
            return redirect(f'{url}?page={page}#answer-{answer.id}')
    else:
        form = AnswerForm(question=question)

    page_obj = paginate(Answer.objects.for_question(question), request, per_page=ANSWERS_PER_PAGE)
    answers = attach_votes(request.user, page_obj.object_list, AnswerLike, 'answer')
    attach_votes(request.user, [question], QuestionLike, 'question')
    is_question_author = (request.user.is_authenticated
                          and question.author.user_id == request.user.id)
    return render(request, 'questions/index.html', {
        'question': question, 'answers': answers, 'page_obj': page_obj,
        'form': form, 'is_question_author': is_question_author,
    })


# ---------- AJAX ----------

def _vote(request, form_class):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Войдите, чтобы голосовать.'}, status=401)
    form = form_class(request.POST)
    if not form.is_valid():
        status = 404 if form.has_error('id', 'not_found') else 400
        return JsonResponse({'error': 'Некорректный запрос.', 'details': form.errors}, status=status)
    try:
        rating = form.obj.vote(get_profile(request.user), form.value)
    except AlreadyVoted:
        return JsonResponse({'error': 'Вы уже голосовали.'}, status=409)
    return JsonResponse({'rating': rating, 'vote': form.value})


@require_POST
def vote_question(request):
    return _vote(request, QuestionVoteForm)


@require_POST
def vote_answer(request):
    return _vote(request, AnswerVoteForm)


@require_POST
def mark_correct(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Войдите, чтобы отметить ответ.'}, status=401)
    form = CorrectAnswerForm(request.POST, profile=get_profile(request.user))
    if not form.is_valid():
        if form.has_error(NON_FIELD_ERRORS, 'forbidden'):
            status = 403
        elif form.has_error(NON_FIELD_ERRORS, 'not_found'):
            status = 404
        else:
            status = 400
        message = form.non_field_errors()[0] if form.non_field_errors() else 'Некорректный запрос.'
        return JsonResponse({'error': message}, status=status)
    answer = form.save()
    return JsonResponse({'answer_id': answer.id, 'is_correct': answer.is_correct})
