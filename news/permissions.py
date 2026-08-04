from rest_framework import permissions


class IsJournalist(permissions.BasePermission):
    """Only journalists may create articles/newsletters."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == 'journalist'
        )


class IsEditorOrJournalist(permissions.BasePermission):
    """Editors and journalists may update/delete. Journalists may only
    edit/delete their own articles; editors may act on any article."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in ('editor', 'journalist')
        )

    def has_object_permission(self, request, view, obj):
        if request.user.role == 'editor':
            return True
        return getattr(obj, 'author_id', None) == request.user.id


class ArticleAccessPermission(permissions.BasePermission):
    """
    Combined object-level permission for the Article viewset:
    - Readers: read-only (view).
    - Journalists: full CRUD on their own articles, read-only on others.
    - Editors: full CRUD (approve/update/delete) on any article, but cannot
      create articles (creation is restricted to journalists).
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method == 'POST':
            return request.user.role == 'journalist'
        return True

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        if request.user.role == 'editor':
            return True
        if request.user.role == 'journalist':
            return obj.author_id == request.user.id
        return False
