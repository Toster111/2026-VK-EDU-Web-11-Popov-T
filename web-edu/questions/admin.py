from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from core.models import Profile
from .models import Tag, Question, Answer, QuestionLike, AnswerLike


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False


class AnswerInline(admin.TabularInline):
    model = Answer
    fields = ('author_name', 'content', 'rating', 'is_correct')
    readonly_fields = ('author_name',)
    extra = 0
    show_change_link = True

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('author__user')

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description='Автор')
    def author_name(self, obj):
        return obj.author.user.username


admin.site.unregister(User)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_select_related = ('profile',)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user')
    search_fields = ('user__username',)
    raw_id_fields = ('user',)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'popularity')
    search_fields = ('name',)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('header', 'author', 'rating', 'answers_count', 'date')
    search_fields = ('header', 'text')
    list_filter = ('date', 'tags')
    list_select_related = ('author__user',)
    raw_id_fields = ('author',)
    inlines = [AnswerInline]


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('id', 'question', 'author', 'rating', 'is_correct')
    search_fields = ('content',)
    list_filter = ('is_correct', 'date')
    list_select_related = ('author__user', 'question')
    raw_id_fields = ('author', 'question')


@admin.register(QuestionLike)
class QuestionLikeAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'question', 'value')
    raw_id_fields = ('user', 'question')
    search_fields = ('user__user__username',)
    list_filter = ('question__date',)
    list_select_related = ('user__user', 'question')


@admin.register(AnswerLike)
class AnswerLikeAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'answer', 'value')
    raw_id_fields = ('user', 'answer')
    search_fields = ('user__user__username',)
    list_filter = ('answer__date',)
    list_select_related = ('user__user', 'answer')
