from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register('articles', api_views.ArticleViewSet, basename='api-article')
router.register('newsletters', api_views.NewsletterViewSet, basename='api-newsletter')
router.register('publishers', api_views.PublisherViewSet, basename='api-publisher')
router.register('users', api_views.UserViewSet, basename='api-user')

urlpatterns = [
    path('token/', obtain_auth_token, name='api_token'),
    path('login/', obtain_auth_token, name='api_login'),
    path('', include(router.urls)),
]
