import random

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import connection
from faker import Faker

from core.models import Profile
from questions.models import Tag, Question, Answer, QuestionLike, AnswerLike

BATCH = 10_000


class Command(BaseCommand):
    help = 'Заполняет БД тестовыми данными: fill_db [ratio]'

    def add_arguments(self, parser):
        parser.add_argument('ratio', type=int)

    def handle(self, *args, **opts):
        r = opts['ratio']
        fake = Faker('ru_RU')
        pwd = make_password('test1234')  # один хэш на всех

        # Чтобы не было ошибки при повторном запуске, можно добавить очистку (опционально)
        # self.stdout.write("Очистка старых данных...")
        # User.objects.filter(username__startswith='user').delete()
        # Tag.objects.all().delete()
        # Question.objects.all().delete()

        self.stdout.write("Создание пользователей...")
        User.objects.bulk_create(
            [User(username=f'user{i}', email=f'user{i}@example.com', password=pwd)
             for i in range(r)], batch_size=BATCH)

        user_ids = list(User.objects.filter(username__startswith='user')
                        .values_list('id', flat=True))
        Profile.objects.bulk_create([Profile(user_id=u) for u in user_ids], batch_size=BATCH)
        profiles = list(Profile.objects.values_list('id', flat=True))

        self.stdout.write("Создание тегов...")
        Tag.objects.bulk_create([Tag(name=f'{fake.word()}-{i}') for i in range(r)],
                                batch_size=BATCH)
        tag_ids = list(Tag.objects.values_list('id', flat=True))

        self.stdout.write("Создание вопросов...")
        Question.objects.bulk_create([
            Question(author_id=random.choice(profiles),
                     header=fake.sentence(nb_words=6)[:255],
                     text=fake.paragraph(nb_sentences=5),
                     date=fake.date_time_between(start_date='-1y', tzinfo=None),
                     views=random.randint(0, 1000)) # <-- ДОБАВИЛИ views
            for _ in range(r * 10)], batch_size=BATCH)
        q_ids = list(Question.objects.values_list('id', flat=True))

        self.stdout.write("Привязка тегов...")
        Through = Question.tags.through
        Through.objects.bulk_create([
            Through(question_id=q, tag_id=t)
            for q in q_ids for t in random.sample(tag_ids, k=min(3, len(tag_ids)))
        ], batch_size=BATCH)

        self.stdout.write("Создание ответов...")
        Answer.objects.bulk_create([
            Answer(question_id=random.choice(q_ids), author_id=random.choice(profiles),
                   content=fake.paragraph(nb_sentences=3),
                   is_correct=random.choice([True, False, False, False, False])) # <-- ДОБАВИЛИ is_correct
            for _ in range(r * 100)], batch_size=BATCH)
        a_ids = list(Answer.objects.values_list('id', flat=True))

        self.stdout.write("Создание лайков...")
        total = r * 200
        q_pairs, a_pairs = set(), set()
        while len(q_pairs) + len(a_pairs) < total:
            if random.random() < 0.5:
                q_pairs.add((random.choice(profiles), random.choice(q_ids)))
            else:
                a_pairs.add((random.choice(profiles), random.choice(a_ids)))
        QuestionLike.objects.bulk_create(
            [QuestionLike(user_id=u, question_id=q, value=1) for u, q in q_pairs], batch_size=BATCH)
        AnswerLike.objects.bulk_create(
            [AnswerLike(user_id=u, answer_id=a, value=1) for u, a in a_pairs], batch_size=BATCH)

        self.stdout.write("Обновление счетчиков...")
        # пересчёт денормализованных счётчиков
        q_t, a_t = Question._meta.db_table, Answer._meta.db_table
        ql_t, al_t = QuestionLike._meta.db_table, AnswerLike._meta.db_table
        t_t = Tag._meta.db_table
        th_t = Through._meta.db_table # Таблица связи тегов и вопросов

        with connection.cursor() as c:
            # Обновляем рейтинг вопросов и количество ответов
            c.execute(f'''UPDATE {q_t} q SET
                rating = (SELECT COUNT(*) FROM {ql_t} l WHERE l.question_id = q.id),
                answers_count = (SELECT COUNT(*) FROM {a_t} a WHERE a.question_id = q.id)''')

            # Обновляем рейтинг ответов
            c.execute(f'''UPDATE {a_t} a SET
                rating = (SELECT COUNT(*) FROM {al_t} l WHERE l.answer_id = a.id)''')

            # Обновляем популярность тегов (сколько раз тег привязан к вопросу) <-- ДОБАВИЛИ
            c.execute(f'''UPDATE {t_t} t SET popularity = (
                SELECT COUNT(*) FROM {th_t} th WHERE th.tag_id = t.id)''')

        self.stdout.write(self.style.SUCCESS('Готово! База данных успешно заполнена.'))
