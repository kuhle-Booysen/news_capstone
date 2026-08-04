from rest_framework import permissions


class IsJournalist(permissions.BasePermission):
    """Only journalists may create articles/newsletters."""

    def has_permission(self, request, view):
        """Allow access only to authenticated users with the journalist role."""
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == 'journalist'
        )


class IsEditorOrJournalist(permissions.BasePermission):
    """Editors and journalists may update/delete. Journalists may only
    edit/delete their own articles; editors may act on any article."""

    def has_permission(self, request, view):
        """Allow access only to authenticated editors or journalists."""
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in ('editor', 'journalist')
        )

    def has_object_permission(self, request, view, obj):
        """Editors may act on any object; journalists only on their own."""
        if request.user.role == 'editor':
            return True
        return getattr(obj, 'author_id', None) == request.user.id


class ArticleAccessPermission(permissions.BasePermission):
    """
    Combined object-level permission for the Article viewset.

    Readers get read-only access. Journalists get full CRUD on their own
    articles and read-only access to others. Editors get full CRUD
    (approve/update/delete) on any article but cannot create new ones,
    since creation is restricted to journalists.
    """

    def has_permission(self, request, view):
        """Require authentication for all requests; restrict article creation to journalists."""
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method == 'POST':
            return request.user.role == 'journalist'
        return True

    def has_object_permission(self, request, view, obj):
        """Allow safe methods to everyone; restrict writes to editors and the article's own journalist author."""
        if request.method in permissions.SAFE_METHODS:
            return True
        if request.user.role == 'editor':
            return True
        if request.user.role == 'journalist':
            return obj.author_id == request.user.id
        return False

