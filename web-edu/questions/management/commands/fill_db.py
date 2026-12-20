import random
from datetime import timezone as dt_timezone

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from faker import Faker

from core.models import Profile
from questions.models import Answer, AnswerLike, Question, QuestionLike, Tag

BATCH = 10_000
VOTES = (1, 1, 1, -1)  # примерно три лайка на один дизлайк


def next_user_number():
    """Первый свободный номер для логинов user<N>: повторный запуск не падает."""
    names = User.objects.filter(username__regex=r'^user[0-9]+$').values_list('username', flat=True)
    return max((int(name[4:]) for name in names), default=-1) + 1


def unique_tag_names(fake, count):
    taken = set(Tag.objects.values_list('name', flat=True))
    names = []
    while len(names) < count:
        name = f'{fake.word()}-{random.randint(0, 99999)}'
        if name not in taken:
            taken.add(name)
            names.append(name)
    return names


def create_in_chunks(model, total, make):
    """Создаёт total объектов пачками, возвращает их id (в памяти хранятся только id)."""
    ids = []
    for start in range(0, total, BATCH):
        count = min(BATCH, total - start)
        created = model.objects.bulk_create([make(start + i) for i in range(count)])
        ids.extend(obj.pk for obj in created)
    return ids


def create_likes(like_model, fk_name, profile_ids, target_ids, wanted):
    """Уникальные пары (пользователь, объект) выбираются без повторов и без цикла-«рулетки»."""
    space = len(profile_ids) * len(target_ids)
    count = min(wanted, space)
    rows = []
    for n in random.sample(range(space), count):
        p_idx, t_idx = divmod(n, len(target_ids))
        rows.append(like_model(user_id=profile_ids[p_idx], value=random.choice(VOTES),
                               **{f'{fk_name}_id': target_ids[t_idx]}))
        if len(rows) >= BATCH:
            like_model.objects.bulk_create(rows)
            rows = []
    if rows:
        like_model.objects.bulk_create(rows)
    return count


class Command(BaseCommand):
    help = 'Заполняет БД тестовыми данными: python manage.py fill_db <ratio>'

    def add_arguments(self, parser):
        parser.add_argument('ratio', type=int, help='коэффициент заполнения')

    @transaction.atomic  # при любой ошибке откатывается всё, что создано в этом запуске
    def handle(self, *args, **options):
        ratio = options['ratio']
        if ratio < 1:
            raise CommandError('ratio должен быть положительным целым числом')

        fake = Faker('ru_RU')
        password = make_password('test1234')  # один хэш на всех, иначе хэширование займёт часы
        first = next_user_number()

        user_ids = create_in_chunks(User, ratio, lambda i: User(
            username=f'user{first + i}', email=f'user{first + i}@example.com', password=password))
        profile_ids = create_in_chunks(Profile, ratio, lambda i: Profile(user_id=user_ids[i]))

        tag_names = unique_tag_names(fake, ratio)
        tag_ids = create_in_chunks(Tag, ratio, lambda i: Tag(name=tag_names[i]))

        question_ids = create_in_chunks(Question, ratio * 10, lambda i: Question(
            author_id=random.choice(profile_ids),
            header=fake.sentence(nb_words=6)[:255],
            text=fake.paragraph(nb_sentences=5),
            date=fake.date_time_between(start_date='-1y', tzinfo=dt_timezone.utc)))

        Through = Question.tags.through
        rows = []
        for q_id in question_ids:
            for t_id in random.sample(tag_ids, k=min(3, len(tag_ids))):
                rows.append(Through(question_id=q_id, tag_id=t_id))
            if len(rows) >= BATCH:
                Through.objects.bulk_create(rows)
                rows = []
        if rows:
            Through.objects.bulk_create(rows)

        answer_ids = create_in_chunks(Answer, ratio * 100, lambda i: Answer(
            question_id=random.choice(question_ids), author_id=random.choice(profile_ids),
            content=fake.paragraph(nb_sentences=3),
            date=fake.date_time_between(start_date='-14d', tzinfo=dt_timezone.utc)))

        total_likes = ratio * 200
        q_likes = create_likes(QuestionLike, 'question', profile_ids, question_ids, total_likes // 2)
        a_likes = create_likes(AnswerLike, 'answer', profile_ids, answer_ids, total_likes - q_likes)

        # пересчёт счётчиков только для созданных в этом запуске строк:
        # рейтинги = SUM оценок, число ответов и популярность тегов = COUNT
        q_t, a_t = Question._meta.db_table, Answer._meta.db_table
        ql_t, al_t = QuestionLike._meta.db_table, AnswerLike._meta.db_table
        tag_t, thr_t = Tag._meta.db_table, Through._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(f'''
                UPDATE {q_t} q SET
                    rating = COALESCE((SELECT SUM(l.value) FROM {ql_t} l WHERE l.question_id = q.id), 0),
                    answers_count = (SELECT COUNT(*) FROM {a_t} a WHERE a.question_id = q.id)
                WHERE q.id BETWEEN %s AND %s''', [min(question_ids), max(question_ids)])
            cursor.execute(f'''
                UPDATE {a_t} a SET
                    rating = COALESCE((SELECT SUM(l.value) FROM {al_t} l WHERE l.answer_id = a.id), 0)
                WHERE a.id BETWEEN %s AND %s''', [min(answer_ids), max(answer_ids)])
            cursor.execute(f'''
                UPDATE {tag_t} t SET
                    popularity = (SELECT COUNT(*) FROM {thr_t} x WHERE x.tag_id = t.id)
                WHERE t.id BETWEEN %s AND %s''', [min(tag_ids), max(tag_ids)])

        self.stdout.write(self.style.SUCCESS(
            f'Готово: пользователей {len(user_ids)}, вопросов {len(question_ids)}, '
            f'ответов {len(answer_ids)}, тегов {len(tag_ids)}, оценок {q_likes + a_likes}'))
