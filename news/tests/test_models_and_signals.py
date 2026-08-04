from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings

from news.models import Article, Publisher

User = get_user_model()


class RoleGroupTests(TestCase):
    def test_user_assigned_to_group_matching_role(self):
        journalist = User.objects.create_user(
            username='jane', password='pw12345', role='journalist'
        )
        self.assertTrue(journalist.groups.filter(name='Journalist').exists())
        self.assertTrue(journalist.has_perm('news.add_article'))

        reader = User.objects.create_user(
            username='ray', password='pw12345', role='reader'
        )
        self.assertTrue(reader.groups.filter(name='Reader').exists())
        self.assertFalse(reader.has_perm('news.add_article'))
        self.assertTrue(reader.has_perm('news.view_article'))

    def test_editor_permissions(self):
        editor = User.objects.create_user(
            username='ed', password='pw12345', role='editor'
        )
        self.assertTrue(editor.has_perm('news.change_article'))
        self.assertTrue(editor.has_perm('news.delete_article'))
        self.assertFalse(editor.has_perm('news.add_article'))

    def test_role_switch_clears_reader_fields(self):
        journalist = User.objects.create_user(
            username='sam', password='pw12345', role='journalist'
        )
        reader = User.objects.create_user(
            username='pat', password='pw12345', role='reader'
        )
        reader.subscriptions_journalists.add(journalist)
        self.assertEqual(reader.subscriptions_journalists.count(), 1)

        reader.role = 'journalist'
        reader.save()
        self.assertEqual(reader.subscriptions_journalists.count(), 0)


class ArticleStatusTests(TestCase):
    def setUp(self):
        self.journalist = User.objects.create_user(
            username='writer2', password='pw12345', role='journalist',
        )
        self.article = Article.objects.create(
            title='Draft', content='Body text', author=self.journalist,
        )

    def test_default_status_is_pending(self):
        self.assertEqual(self.article.status, 'pending')

    def test_rejecting_sets_status_and_clears_approved(self):
        self.article.rejected = True
        self.article.save()
        self.assertEqual(self.article.status, 'rejected')
        self.assertFalse(self.article.approved)

    def test_approving_a_rejected_article_clears_rejected(self):
        self.article.rejected = True
        self.article.save()
        self.article.approved = True
        self.article.save()
        self.assertEqual(self.article.status, 'approved')
        self.assertFalse(self.article.rejected)


@override_settings(X_POST_ENABLED=False)
class ArticleApprovalSignalTests(TestCase):
    def setUp(self):
        self.journalist = User.objects.create_user(
            username='writer', password='pw12345', role='journalist',
            email='writer@example.com',
        )
        self.reader = User.objects.create_user(
            username='reader1', password='pw12345', role='reader',
            email='reader1@example.com',
        )
        self.reader.subscriptions_journalists.add(self.journalist)
        self.article = Article.objects.create(
            title='Breaking news', content='Body text', author=self.journalist,
        )

    def test_no_email_sent_on_creation(self):
        self.assertEqual(len(mail.outbox), 0)

    def test_email_sent_exactly_once_on_approval(self):
        self.article.approved = True
        self.article.save()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('reader1@example.com', mail.outbox[0].to)

        # Saving again (already approved) must not re-send.
        self.article.title = 'Breaking news (updated)'
        self.article.save()
        self.assertEqual(len(mail.outbox), 1)

    @patch('news.signals.requests.post')
    def test_x_post_called_when_enabled(self, mock_post):
        with self.settings(X_POST_ENABLED=True, X_BEARER_TOKEN='token'):
            self.article.approved = True
            self.article.save()
        mock_post.assert_called_once()

    @patch('news.signals.requests.post')
    def test_x_post_not_called_when_disabled(self, mock_post):
        self.article.approved = True
        self.article.save()
        mock_post.assert_not_called()

    def test_publisher_subscribers_notified(self):
        publisher = Publisher.objects.create(name='Daily Times')
        publisher.journalists.add(self.journalist)
        pub_reader = User.objects.create_user(
            username='pubfan', password='pw12345', role='reader',
            email='pubfan@example.com',
        )
        pub_reader.subscriptions_publishers.add(publisher)
        pub_article = Article.objects.create(
            title='Publisher article', content='Text', author=self.journalist,
            publisher=publisher,
        )
        pub_article.approved = True
        pub_article.save()
        self.assertTrue(any('pubfan@example.com' in m.to for m in mail.outbox))
