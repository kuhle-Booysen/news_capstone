from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from news.models import Article, Publisher

User = get_user_model()


class ArticleAPITestCase(APITestCase):
    def setUp(self):
        self.journalist = User.objects.create_user(
            username='journo', password='pw12345', role='journalist'
        )
        self.other_journalist = User.objects.create_user(
            username='journo2', password='pw12345', role='journalist'
        )
        self.editor = User.objects.create_user(
            username='editor1', password='pw12345', role='editor'
        )
        self.reader = User.objects.create_user(
            username='reader1', password='pw12345', role='reader'
        )
        self.publisher = Publisher.objects.create(name='Herald')
        self.reader.subscriptions_publishers.add(self.publisher)

        self.approved_article = Article.objects.create(
            title='Approved story', content='...', author=self.journalist,
            publisher=self.publisher, approved=True,
        )
        self.pending_article = Article.objects.create(
            title='Pending story', content='...', author=self.other_journalist,
            approved=False,
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    # --- Authenticated access per role ---
    def test_unauthenticated_request_rejected(self):
        response = self.client.get('/api/articles/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_reader_can_list_approved_articles(self):
        self.auth(self.reader)
        response = self.client.get('/api/articles/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = [a['title'] for a in response.data]
        self.assertIn('Approved story', titles)
        self.assertNotIn('Pending story', titles)

    # --- Reader subscribed-content only ---
    def test_reader_subscribed_endpoint_filters_by_subscription(self):
        unsub_journalist = User.objects.create_user(
            username='stranger', password='pw12345', role='journalist'
        )
        Article.objects.create(
            title='Not subscribed', content='...', author=unsub_journalist, approved=True,
        )
        self.auth(self.reader)
        response = self.client.get('/api/articles/subscribed/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = [a['title'] for a in response.data]
        self.assertIn('Approved story', titles)
        self.assertNotIn('Not subscribed', titles)

    # --- Journalist can create ---
    def test_journalist_can_create_article(self):
        self.auth(self.journalist)
        response = self.client.post('/api/articles/', {
            'title': 'New piece', 'content': 'Body',
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['author'], self.journalist.id)

    def test_reader_cannot_create_article(self):
        self.auth(self.reader)
        response = self.client.post('/api/articles/', {
            'title': 'Nope', 'content': 'Body',
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # --- Editor can approve/delete; journalist restricted to own ---
    def test_editor_can_update_any_article(self):
        self.auth(self.editor)
        response = self.client.patch(
            f'/api/articles/{self.pending_article.id}/', {'approved': True}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)

    def test_editor_can_delete_article(self):
        self.auth(self.editor)
        response = self.client.delete(f'/api/articles/{self.approved_article.id}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_journalist_cannot_edit_others_unapproved_article(self):
        # Unapproved articles by other journalists aren't even visible, so
        # this correctly 404s rather than 403s (no information leak about
        # unpublished work).
        self.auth(self.journalist)
        response = self.client.patch(
            f'/api/articles/{self.pending_article.id}/', {'title': 'Hijacked'}
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_journalist_cannot_edit_others_approved_article(self):
        self.auth(self.other_journalist)
        response = self.client.patch(
            f'/api/articles/{self.approved_article.id}/', {'title': 'Hijacked'}
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_journalist_cannot_self_approve(self):
        self.auth(self.other_journalist)
        response = self.client.patch(
            f'/api/articles/{self.pending_article.id}/', {'approved': True}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.pending_article.refresh_from_db()
        self.assertFalse(self.pending_article.approved)

    def test_journalist_can_edit_own_article(self):
        self.auth(self.other_journalist)
        response = self.client.patch(
            f'/api/articles/{self.pending_article.id}/', {'title': 'Updated by owner'}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_reader_cannot_delete_article(self):
        self.auth(self.reader)
        response = self.client.delete(f'/api/articles/{self.approved_article.id}/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # --- Retrieve single article ---
    def test_retrieve_single_article(self):
        self.auth(self.reader)
        response = self.client.get(f'/api/articles/{self.approved_article.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Approved story')


class TokenAuthTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='tokenuser', password='pw12345', role='reader'
        )

    def test_obtain_token_with_valid_credentials(self):
        response = self.client.post('/api/token/', {
            'username': 'tokenuser', 'password': 'pw12345',
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)

    def test_obtain_token_with_invalid_credentials_fails(self):
        response = self.client.post('/api/token/', {
            'username': 'tokenuser', 'password': 'wrongpass',
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
