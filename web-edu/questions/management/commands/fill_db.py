import random
from datetime import timezone as dt_timezone

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import connection
from faker import Faker

from core.models import Profile
from questions.models import Tag, Question, Answer, QuestionLike, AnswerLike

BATCH = 10_000


class Command(BaseCommand):
    help = 'Заполняет БД тестовыми данными: python manage.py fill_db <ratio>'

    def add_arguments(self, parser):
        parser.add_argument('ratio', type=int)

    def handle(self, *args, **opts):
        r = opts['ratio']
        fake = Faker('ru_RU')
        pwd = make_password('test1234')  # один хэш на всех, иначе будет очень долго

        User.objects.bulk_create(
            [User(username=f'user{i}', email=f'user{i}@example.com', password=pwd)
             for i in range(r)], batch_size=BATCH)
        user_ids = list(User.objects.filter(username__startswith='user')
                        .values_list('id', flat=True))
        Profile.objects.bulk_create([Profile(user_id=u) for u in user_ids], batch_size=BATCH)
        profiles = list(Profile.objects.values_list('id', flat=True))

        Tag.objects.bulk_create([Tag(name=f'{fake.word()}-{i}') for i in range(r)],
                                batch_size=BATCH)
        tag_ids = list(Tag.objects.values_list('id', flat=True))

        Question.objects.bulk_create([
            Question(author_id=random.choice(profiles),
                     header=fake.sentence(nb_words=6)[:255],
                     text=fake.paragraph(nb_sentences=5),
                     date=fake.date_time_between(start_date='-1y', tzinfo=dt_timezone.utc))
            for _ in range(r * 10)], batch_size=BATCH)
        q_ids = list(Question.objects.values_list('id', flat=True))

        Through = Question.tags.through
        Through.objects.bulk_create([
            Through(question_id=q, tag_id=t)
            for q in q_ids for t in random.sample(tag_ids, k=min(3, len(tag_ids)))
        ], batch_size=BATCH)

        Answer.objects.bulk_create([
            Answer(question_id=random.choice(q_ids), author_id=random.choice(profiles),
                   content=fake.paragraph(nb_sentences=3))
            for _ in range(r * 100)], batch_size=BATCH)
        a_ids = list(Answer.objects.values_list('id', flat=True))

        # лайки: пары (пользователь, объект) уникальны, поэтому набираем в множества
        total = r * 200
        q_pairs, a_pairs = set(), set()
        while len(q_pairs) + len(a_pairs) < total:
            if random.random() < 0.5:
                q_pairs.add((random.choice(profiles), random.choice(q_ids)))
            else:
                a_pairs.add((random.choice(profiles), random.choice(a_ids)))
        QuestionLike.objects.bulk_create(
            [QuestionLike(user_id=u, question_id=q) for u, q in q_pairs], batch_size=BATCH)
        AnswerLike.objects.bulk_create(
            [AnswerLike(user_id=u, answer_id=a) for u, a in a_pairs], batch_size=BATCH)

        # пересчёт счётчиков: по одному запросу на таблицу
        q_t, a_t = Question._meta.db_table, Answer._meta.db_table
        ql_t, al_t = QuestionLike._meta.db_table, AnswerLike._meta.db_table
        tag_t, thr_t = Tag._meta.db_table, Through._meta.db_table
        with connection.cursor() as c:
            c.execute(f'''UPDATE {q_t} q SET
                rating = (SELECT COALESCE(SUM(l.value), 0) FROM {ql_t} l WHERE l.question_id = q.id),
                answers_count = (SELECT COALESCE(SUM(l.value), 0) FROM {a_t} a WHERE a.question_id = q.id)''')
            c.execute(f'''UPDATE {a_t} a SET
                rating = (SELECT COALESCE(SUM(l.value), 0) FROM {al_t} l WHERE l.answer_id = a.id)''')
            c.execute(f'''UPDATE {tag_t} t SET
                popularity = (SELECT COALESCE(SUM(l.value), 0) FROM {thr_t} x WHERE x.tag_id = t.id)''')

        self.stdout.write(self.style.SUCCESS('Готово'))
