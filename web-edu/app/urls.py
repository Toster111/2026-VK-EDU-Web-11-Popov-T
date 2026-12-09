from django.contrib import admin
from django.urls import path, include
from django.conf import settings # <-- Обязательно добавь импорт настроек

# Твои импорты вьюх...
from questions import views as questions_views
from core import views as core_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', questions_views.base, name="base"),
    path('ask/', questions_views.ask, name="ask"),
    path('hot/', questions_views.hot, name="hot"),
    path('tags/<str:tag>/', questions_views.tags, name="tags"),
    path('index/<int:question_id>/', questions_views.index, name="index"),
    path('login/', core_views.login, name="login"),
    path('signup/', core_views.signup, name="signup"),
    path('profile/', core_views.profile, name="profile"),
    path('logout/', core_views.logout, name="logout"),
]

# Правильное подключение Debug Toolbar
if settings.DEBUG:
    import debug_toolbar
    urlpatterns = [
        path('__debug__/', include(debug_toolbar.urls)),
    ] + urlpatterns  # <--- Здесь должно быть слово urlpatterns, а не ...
