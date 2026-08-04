from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from news.models import Article

User = get_user_model()


@override_settings(X_POST_ENABLED=False)
class ReviewQueueRejectTests(TestCase):
    def setUp(self):
        self.editor = User.objects.create_user(
            username='ed1', password='pw12345', role='editor',
        )
        self.journalist = User.objects.create_user(
            username='jour1', password='pw12345', role='journalist',
        )
        self.reader = User.objects.create_user(
            username='read1', password='pw12345', role='reader',
        )
        self.article = Article.objects.create(
            title='Pending story', content='Body', author=self.journalist,
        )

    def test_editor_can_reject_article(self):
        self.client.login(username='ed1', password='pw12345')
        response = self.client.post(
            reverse('news:reject_article', args=[self.article.pk])
        )
        self.assertRedirects(response, reverse('news:review_queue'))
        self.article.refresh_from_db()
        self.assertTrue(self.article.rejected)
        self.assertFalse(self.article.approved)

    def test_non_editor_cannot_reject_article(self):
        self.client.login(username='jour1', password='pw12345')
        response = self.client.post(
            reverse('news:reject_article', args=[self.article.pk])
        )
        self.assertRedirects(response, reverse('news:article_list'))
        self.article.refresh_from_db()
        self.assertFalse(self.article.rejected)

    def test_rejected_article_leaves_review_queue(self):
        self.client.login(username='ed1', password='pw12345')
        self.client.post(reverse('news:reject_article', args=[self.article.pk]))
        response = self.client.get(reverse('news:review_queue'))
        self.assertContains(response, 'Nothing awaiting review')

    def test_reader_cannot_reject_article(self):
        self.client.login(username='read1', password='pw12345')
        response = self.client.post(
            reverse('news:reject_article', args=[self.article.pk])
        )
        self.assertRedirects(response, reverse('news:article_list'))


@override_settings(X_POST_ENABLED=False)
class MyArticlesDashboardTests(TestCase):
    def setUp(self):
        self.journalist = User.objects.create_user(
            username='jour2', password='pw12345', role='journalist',
        )
        self.other_journalist = User.objects.create_user(
            username='jour3', password='pw12345', role='journalist',
        )
        self.reader = User.objects.create_user(
            username='read2', password='pw12345', role='reader',
        )
        self.own_article = Article.objects.create(
            title='My own story', content='Body', author=self.journalist,
        )
        Article.objects.create(
            title='Someone elses story', content='Body', author=self.other_journalist,
        )

    def test_journalist_sees_only_their_own_articles(self):
        self.client.login(username='jour2', password='pw12345')
        response = self.client.get(reverse('news:my_articles'))
        self.assertContains(response, 'My own story')
        self.assertNotContains(response, 'Someone elses story')

    def test_journalist_sees_pending_status_badge(self):
        self.client.login(username='jour2', password='pw12345')
        response = self.client.get(reverse('news:my_articles'))
        self.assertContains(response, 'Pending review')

    def test_non_journalist_redirected_from_my_articles(self):
        self.client.login(username='read2', password='pw12345')
        response = self.client.get(reverse('news:my_articles'))
        self.assertRedirects(response, reverse('news:article_list'))
