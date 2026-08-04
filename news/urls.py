from django.urls import path

from . import views

app_name = 'news'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.NewsLoginView.as_view(), name='login'),
    path('logout/', views.NewsLogoutView.as_view(), name='logout'),

    path('', views.article_list, name='article_list'),
    path('articles/new/', views.article_create, name='article_create'),
    path('articles/mine/', views.my_articles, name='my_articles'),
    path('articles/<int:pk>/', views.article_detail, name='article_detail'),
    path('articles/<int:pk>/edit/', views.article_edit, name='article_edit'),
    path('articles/<int:pk>/delete/', views.article_delete, name='article_delete'),

    path('review/', views.review_queue, name='review_queue'),
    path('review/<int:pk>/approve/', views.approve_article, name='approve_article'),
    path('review/<int:pk>/reject/', views.reject_article, name='reject_article'),

    path('newsletters/', views.newsletter_list, name='newsletter_list'),
    path('newsletters/new/', views.newsletter_create, name='newsletter_create'),

    path('subscriptions/', views.manage_subscriptions, name='manage_subscriptions'),
]
