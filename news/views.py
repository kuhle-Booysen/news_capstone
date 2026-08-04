from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ArticleForm, CustomUserCreationForm, NewsletterForm, SubscriptionForm
from .models import Article, Newsletter


def register(request):
    """Handle new user sign-up: create the account, log the user in, and redirect to the article list."""
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Welcome! Your account has been created.')
            return redirect('news:article_list')
    else:
        form = CustomUserCreationForm()
    return render(request, 'news/register.html', {'form': form})


class NewsLoginView(LoginView):
    """Login view using the app's custom login template."""
    template_name = 'news/login.html'


class NewsLogoutView(LogoutView):
    """Logout view that redirects back to the login page."""
    next_page = 'news:login'


@login_required
def article_list(request):
    """Display all approved articles."""
    articles = Article.objects.filter(approved=True)
    return render(request, 'news/article_list.html', {'articles': articles})


@login_required
def article_detail(request, pk):
    """Show a single article's detail page, restricted to editors and the article's author unless it is approved."""
    article = get_object_or_404(Article, pk=pk)
    is_owner_or_editor = (
        request.user.role == 'editor' or article.author_id == request.user.id
    )
    if not article.approved and not is_owner_or_editor:
        messages.error(request, 'That article is not available.')
        return redirect('news:article_list')
    return render(request, 'news/article_detail.html', {'article': article})


@permission_required('news.add_article', raise_exception=True)
def article_create(request):
    """Create a new article authored by the current user and submit it for review."""
    if request.method == 'POST':
        form = ArticleForm(request.POST)
        if form.is_valid():
            article = form.save(commit=False)
            article.author = request.user
            article.save()
            messages.success(request, 'Article submitted for review.')
            return redirect('news:article_detail', pk=article.pk)
    else:
        form = ArticleForm()
    return render(request, 'news/article_form.html', {'form': form, 'title': 'New article'})


@permission_required('news.change_article', raise_exception=True)
def article_edit(request, pk):
    """Edit an existing article; journalists may only edit their own articles."""
    article = get_object_or_404(Article, pk=pk)
    if request.user.role == 'journalist' and article.author_id != request.user.id:
        messages.error(request, "You can only edit your own articles.")
        return redirect('news:article_list')
    if request.method == 'POST':
        form = ArticleForm(request.POST, instance=article)
        if form.is_valid():
            form.save()
            messages.success(request, 'Article updated.')
            return redirect('news:article_detail', pk=article.pk)
    else:
        form = ArticleForm(instance=article)
    return render(request, 'news/article_form.html', {'form': form, 'title': 'Edit article'})


@permission_required('news.delete_article', raise_exception=True)
def article_delete(request, pk):
    """Delete an article after confirmation; journalists may only delete their own articles."""
    article = get_object_or_404(Article, pk=pk)
    if request.user.role == 'journalist' and article.author_id != request.user.id:
        messages.error(request, "You can only delete your own articles.")
        return redirect('news:article_list')
    if request.method == 'POST':
        article.delete()
        messages.success(request, 'Article deleted.')
        return redirect('news:article_list')
    return render(request, 'news/article_confirm_delete.html', {'article': article})


@login_required
def review_queue(request):
    """Show editors the list of articles still awaiting approval or rejection."""
    if request.user.role != 'editor':
        messages.error(request, 'Only editors can review articles.')
        return redirect('news:article_list')
    pending = Article.objects.filter(approved=False, rejected=False)
    return render(request, 'news/review_queue.html', {'articles': pending})


@login_required
def approve_article(request, pk):
    """Approve an article, triggering the approval signal (email + X post)."""
    if request.user.role != 'editor':
        messages.error(request, 'Only editors can approve articles.')
        return redirect('news:article_list')
    article = get_object_or_404(Article, pk=pk)
    article.approved = True
    article.save()  # triggers the approval signal: email + X post
    messages.success(request, f'"{article.title}" approved and published.')
    return redirect('news:review_queue')


@login_required
def reject_article(request, pk):
    """Reject an article so it no longer appears in the review queue as pending."""
    if request.user.role != 'editor':
        messages.error(request, 'Only editors can reject articles.')
        return redirect('news:article_list')
    article = get_object_or_404(Article, pk=pk)
    article.rejected = True
    article.save()
    messages.success(request, f'"{article.title}" was rejected.')
    return redirect('news:review_queue')


@login_required
def my_articles(request):
    """Show a journalist's dashboard of their own submitted articles."""
    if request.user.role != 'journalist':
        messages.error(request, 'Only journalists have a "my articles" dashboard.')
        return redirect('news:article_list')
    articles = Article.objects.filter(author=request.user)
    return render(request, 'news/my_articles.html', {'articles': articles})


@login_required
def newsletter_list(request):
    """Display all newsletters."""
    newsletters = Newsletter.objects.all()
    return render(request, 'news/newsletter_list.html', {'newsletters': newsletters})


@permission_required('news.add_newsletter', raise_exception=True)
def newsletter_create(request):
    """Create a new newsletter authored by the current user."""
    if request.method == 'POST':
        form = NewsletterForm(request.POST, author=request.user)
        if form.is_valid():
            newsletter = form.save(commit=False)
            newsletter.author = request.user
            newsletter.save()
            form.save_m2m()
            messages.success(request, 'Newsletter created.')
            return redirect('news:newsletter_list')
    else:
        form = NewsletterForm(author=request.user)
    return render(request, 'news/newsletter_form.html', {'form': form})


@login_required
def manage_subscriptions(request):
    """Let a reader update which publishers and journalists they are subscribed to."""
    if request.user.role != 'reader':
        messages.error(request, 'Only readers manage subscriptions.')
        return redirect('news:article_list')
    if request.method == 'POST':
        form = SubscriptionForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subscriptions updated.')
            return redirect('news:article_list')
    else:
        form = SubscriptionForm(instance=request.user)
    return render(request, 'news/subscriptions.html', {'form': form})
