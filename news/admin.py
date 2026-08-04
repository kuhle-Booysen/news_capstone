from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Article, CustomUser, Newsletter, Publisher


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Role & subscriptions', {
            'fields': ('role', 'subscriptions_publishers', 'subscriptions_journalists')
        }),
    )
    list_display = ('username', 'email', 'role', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_superuser')


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    list_display = ('name',)
    filter_horizontal = ('editors', 'journalists')


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'publisher', 'approved', 'rejected', 'created_at')
    list_filter = ('approved', 'rejected', 'publisher')
    search_fields = ('title', 'content')
    actions = ['approve_articles', 'reject_articles']

    @admin.action(description='Approve selected articles')
    def approve_articles(self, request, queryset):
        for article in queryset:
            article.approved = True
            article.save()

    @admin.action(description='Reject selected articles')
    def reject_articles(self, request, queryset):
        for article in queryset:
            article.rejected = True
            article.save()


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'created_at')
    filter_horizontal = ('articles',)
