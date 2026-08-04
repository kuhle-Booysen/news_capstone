from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Article, CustomUser, Newsletter


class CustomUserCreationForm(UserCreationForm):
    role = forms.ChoiceField(choices=CustomUser.Role.choices)

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ('username', 'email', 'role')


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ['title', 'content', 'publisher']


class NewsletterForm(forms.ModelForm):
    class Meta:
        model = Newsletter
        fields = ['title', 'description', 'articles']

    def __init__(self, *args, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        if author is not None:
            self.fields['articles'].queryset = Article.objects.filter(author=author)


class SubscriptionForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ['subscriptions_publishers', 'subscriptions_journalists']
