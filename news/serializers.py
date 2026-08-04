from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Article, Newsletter, Publisher

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Serialize a user's public profile fields and their subscriptions."""

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'role',
            'subscriptions_publishers', 'subscriptions_journalists',
        ]
        read_only_fields = ['id']


class PublisherSerializer(serializers.ModelSerializer):
    """Serialize a publisher along with its editors and journalists."""

    class Meta:
        model = Publisher
        fields = ['id', 'name', 'description', 'editors', 'journalists']


class ArticleSerializer(serializers.ModelSerializer):
    """
    Serialize an article, exposing read-only author/publisher display
    fields and the computed approval status alongside the raw model fields.
    """

    author = serializers.PrimaryKeyRelatedField(read_only=True)
    author_username = serializers.CharField(source='author.username', read_only=True)
    publisher_name = serializers.CharField(source='publisher.name', read_only=True, default=None)
    status = serializers.CharField(read_only=True)

    class Meta:
        model = Article
        fields = [
            'id', 'title', 'content', 'author', 'author_username',
            'publisher', 'publisher_name', 'created_at', 'approved',
            'rejected', 'status',
        ]
        read_only_fields = ['id', 'created_at', 'author']

    def create(self, validated_data):
        """Create the article, setting the author to the requesting user."""
        validated_data['author'] = self.context['request'].user
        return super().create(validated_data)


class NewsletterSerializer(serializers.ModelSerializer):
    """Serialize a newsletter, setting the author to the requesting user on create."""

    author = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Newsletter
        fields = ['id', 'title', 'description', 'author', 'created_at', 'articles']
        read_only_fields = ['id', 'created_at', 'author']

    def create(self, validated_data):
        """Create the newsletter, setting the author to the requesting user."""
        validated_data['author'] = self.context['request'].user
        return super().create(validated_data)
