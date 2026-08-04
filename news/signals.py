import logging

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.mail import send_mail
from django.db.models.signals import post_migrate, post_save, pre_save
from django.dispatch import receiver

from .models import Article, Newsletter

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 1. Groups & permissions
#
# Created automatically after `migrate` so the three roles always exist with
# the correct permissions, without needing a manual fixture/admin step.
# ---------------------------------------------------------------------------

ROLE_PERMISSIONS = {
    'Reader': {
        Article: ['view'],
        Newsletter: ['view'],
    },
    'Editor': {
        Article: ['view', 'change', 'delete'],
        Newsletter: ['view', 'change', 'delete'],
    },
    'Journalist': {
        Article: ['add', 'view', 'change', 'delete'],
        Newsletter: ['add', 'view', 'change', 'delete'],
    },
}


@receiver(post_migrate)
def create_roles_and_permissions(sender, **kwargs):
    """After migrating the news app, create/update the Reader, Editor, and
    Journalist groups and assign each the permissions defined in ROLE_PERMISSIONS."""
    if sender.name != 'news':
        return

    for group_name, model_perms in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        perms_to_set = []
        for model, actions in model_perms.items():
            content_type = ContentType.objects.get_for_model(model)
            model_name = model._meta.model_name
            for action in actions:
                codename = f'{action}_{model_name}'
                try:
                    perm = Permission.objects.get(
                        codename=codename, content_type=content_type
                    )
                    perms_to_set.append(perm)
                except Permission.DoesNotExist:
                    logger.warning('Permission %s not found yet, skipping.', codename)
        group.permissions.set(perms_to_set)


# ---------------------------------------------------------------------------
# 2. Assign each user to the Group matching their role
# ---------------------------------------------------------------------------

ROLE_TO_GROUP = {
    'reader': 'Reader',
    'editor': 'Editor',
    'journalist': 'Journalist',
}


@receiver(post_save, sender=get_user_model())
def assign_user_to_role_group(sender, instance, **kwargs):
    """Whenever a user is saved, put them in the Django Group matching their current role."""
    group_name = ROLE_TO_GROUP.get(instance.role)
    if not group_name:
        return
    try:
        group = Group.objects.get(name=group_name)
    except Group.DoesNotExist:
        # Groups are created by create_roles_and_permissions on post_migrate;
        # this guards against user creation happening before that (e.g. in
        # data migrations) without crashing.
        return
    instance.groups.set([group])


# ---------------------------------------------------------------------------
# 3. Article approval workflow (Option 1: Django signals)
#
# pre_save captures whether the article was already approved before this
# save, so post_save can detect the "not approved -> approved" transition
# exactly once (and not re-notify on every subsequent save).
# ---------------------------------------------------------------------------

@receiver(pre_save, sender=Article)
def capture_previous_approval_state(sender, instance, **kwargs):
    """Stash the article's previous approved state on the instance before it's saved."""
    if instance.pk:
        try:
            previous = Article.objects.get(pk=instance.pk)
            instance._was_approved = previous.approved
        except Article.DoesNotExist:
            instance._was_approved = False
    else:
        instance._was_approved = False


@receiver(post_save, sender=Article)
def notify_on_article_approval(sender, instance, created, **kwargs):
    """When an article transitions from not-approved to approved, email subscribers and post to X."""
    was_approved = getattr(instance, '_was_approved', False)
    if instance.approved and not was_approved:
        notify_subscribers_by_email(instance)
        post_to_x(instance)


def _get_subscribers(article):
    """Return the distinct set of readers subscribed to this article's publisher or author."""
    User = get_user_model()
    query = User.objects.filter(role='reader')
    if article.publisher_id:
        query = query.filter(subscriptions_publishers=article.publisher)
    else:
        query = query.filter(subscriptions_journalists=article.author)
    return query.distinct()


def notify_subscribers_by_email(article):
    """Email all subscribers of the article with its title, author, and content."""
    subscribers = _get_subscribers(article)
    recipient_list = [u.email for u in subscribers if u.email]
    if not recipient_list:
        return
    try:
        send_mail(
            subject=f'New article published: {article.title}',
            message=(
                f'{article.title}\nby {article.author}\n\n{article.content}'
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipient_list,
            fail_silently=True,
        )
    except Exception:
        logger.exception('Failed to email subscribers for article %s', article.pk)


def post_to_x(article):
    """Post a notification about the newly approved article to X (Twitter), if configured."""
    if not settings.X_POST_ENABLED:
        logger.info('X_POST_ENABLED is False; skipping post for article %s', article.pk)
        return
    if not settings.X_BEARER_TOKEN:
        logger.warning('No X_BEARER_TOKEN configured; skipping X post.')
        return
    try:
        requests.post(
            'https://api.twitter.com/2/tweets',
            headers={'Authorization': f'Bearer {settings.X_BEARER_TOKEN}'},
            json={'text': f'New article: {article.title}'},
            timeout=5,
        )
    except requests.RequestException:
        logger.exception('Failed to post article %s to X', article.pk)
