from django.urls import path

from . import views

urlpatterns = [
    path('', views.base, name='base'),
    path('hot/', views.hot, name='hot'),
    path('ask/', views.ask, name='ask'),
    path('question/<int:question_id>/', views.index, name='index'),
    path('tag/<str:tag>/', views.tags, name='tags'),
    path('api/question/vote/', views.vote_question, name='vote_question'),
    path('api/answer/vote/', views.vote_answer, name='vote_answer'),
    path('api/answer/correct/', views.mark_correct, name='mark_correct'),
]
