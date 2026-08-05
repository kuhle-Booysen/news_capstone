from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Article, Newsletter, Publisher
from .permissions import ArticleAccessPermission, IsEditorOrJournalist
from .serializers import (
    ArticleSerializer, NewsletterSerializer, PublisherSerializer, UserSerializer,
)

User = get_user_model()


class ArticleViewSet(viewsets.ModelViewSet):
    """
    Article API endpoints::

        GET    /api/articles/              -> all approved articles
        GET    /api/articles/subscribed/   -> approved articles from publishers/
                                               journalists the requesting reader
                                               is subscribed to
        GET    /api/articles/<id>/         -> a single article
        POST   /api/articles/              -> create (journalists only)
        PUT    /api/articles/<id>/         -> update (editors/journalists)
        DELETE /api/articles/<id>/         -> delete (editors/journalists)
    """

    serializer_class = ArticleSerializer
    permission_classes = [ArticleAccessPermission]

    def get_queryset(self):
        user = self.request.user
        queryset = Article.objects.all()
        # Editors/journalists reviewing their own work may need to see
        # unapproved articles too; everyone else only sees approved ones.
        if user.role == 'reader':
            queryset = queryset.filter(approved=True)
        elif user.role == 'journalist':
            queryset = queryset.filter(Q(approved=True) | Q(author=user))
        return queryset

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def subscribed(self, request):
        user = request.user
        articles = Article.objects.filter(approved=True).filter(
            Q(publisher__in=user.subscriptions_publishers.all())
            | Q(author__in=user.subscriptions_journalists.all())
        ).distinct()
        serializer = self.get_serializer(articles, many=True)
        return Response(serializer.data)

    def perform_update(self, serializer):
        # Only editors may approve/reject an article; journalists can
        # still edit their own article's title/content.
        if self.request.user.role != 'editor':
            serializer.validated_data.pop('approved', None)
            serializer.validated_data.pop('rejected', None)
        serializer.save()


class NewsletterViewSet(viewsets.ModelViewSet):
    serializer_class = NewsletterSerializer
    queryset = Newsletter.objects.all()

    def get_permissions(self):
        if self.request.method == 'POST':
            from .permissions import IsJournalist
            return [IsJournalist()]
        if self.request.method in ('PUT', 'PATCH', 'DELETE'):
            return [IsEditorOrJournalist()]
        return [permissions.IsAuthenticated()]


class PublisherViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PublisherSerializer
    queryset = Publisher.objects.all()
    permission_classes = [permissions.IsAuthenticated]


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only: lets an authenticated reader see/manage their own profile
    via GET /api/users/me/."""

    serializer_class = UserSerializer
    queryset = User.objects.all()
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=['get'])
    def me(self, request):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)

