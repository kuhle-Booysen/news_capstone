from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models


class CustomUser(AbstractUser):
    """
    Custom user model with a role field. The role determines which Django
    Group the user belongs to (and therefore which permissions they hold),
    and which of the reader/journalist-only fields below are populated.
    """

    class Role(models.TextChoices):
        READER = 'reader', 'Reader'
        EDITOR = 'editor', 'Editor'
        JOURNALIST = 'journalist', 'Journalist'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.READER)

    # --- Reader-only fields ---
    subscriptions_publishers = models.ManyToManyField(
        'Publisher', blank=True, related_name='subscribed_readers'
    )
    subscriptions_journalists = models.ManyToManyField(
        'self',
        blank=True,
        symmetrical=False,
        related_name='subscribed_readers',
        limit_choices_to={'role': Role.JOURNALIST},
    )

    def clear_role_specific_fields(self):
        """
        Enforce: reader-only fields are empty for non-readers (M2M fields
        can't literally be set to None, so we clear them instead).
        """
        if self.pk and self.role != self.Role.READER:
            self.subscriptions_publishers.clear()
            self.subscriptions_journalists.clear()

    def save(self, *args, **kwargs):
        creating = self.pk is None
        super().save(*args, **kwargs)
        if not creating:
            self.clear_role_specific_fields()

    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'


class Publisher(models.Model):
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField(blank=True)
    editors = models.ManyToManyField(
        CustomUser, blank=True, related_name='editor_for_publishers'
    )
    journalists = models.ManyToManyField(
        CustomUser, blank=True, related_name='journalist_for_publishers'
    )

    def __str__(self):
        return self.name


class Article(models.Model):
    title = models.CharField(max_length=255)
    content = models.TextField()
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='articles',
        limit_choices_to={'role': CustomUser.Role.JOURNALIST},
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='articles',
        help_text='Leave blank for an independent (non-publisher) article.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved = models.BooleanField(default=False)
    rejected = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        if self.author_id and self.author.role != CustomUser.Role.JOURNALIST:
            raise ValidationError('Only users with the Journalist role can author articles.')

    def save(self, *args, **kwargs):
        # approved and rejected are mutually exclusive: whichever one is set
        # True wins and clears the other, so this holds no matter whether the
        # flag was flipped from the web views, the admin, or the API.
        if self.approved:
            self.rejected = False
        elif self.rejected:
            self.approved = False
        super().save(*args, **kwargs)

    @property
    def status(self):
        if self.approved:
            return 'approved'
        if self.rejected:
            return 'rejected'
        return 'pending'

    def __str__(self):
        return self.title


class Newsletter(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='newsletters',
        limit_choices_to={'role': CustomUser.Role.JOURNALIST},
    )
    articles = models.ManyToManyField(Article, blank=True, related_name='newsletters')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title
