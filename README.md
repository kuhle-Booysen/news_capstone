# News Application Capstone

A Django news platform where journalists write articles (independently or
under a publisher), editors review and approve them, and readers subscribe
to publishers/journalists to receive newsletters and approved-article
notifications by email and X (Twitter). Includes a role-secured REST API.

## 1. Setup

```bash
python -m venv venv
source venv/bin/activate        # venv\Scripts\activate on Windows
pip install -r requirements.txt
```

### Database

By default this project is configured for **MariaDB**. Create a database
and user, then set environment variables (or edit `news_project/settings.py`
directly):

```bash
export DB_NAME=news_capstone_db
export DB_USER=news_user
export DB_PASSWORD=your-password
export DB_HOST=localhost
export DB_PORT=3306
```

```sql
CREATE DATABASE news_capstone_db CHARACTER SET utf8mb4;
CREATE USER 'news_user'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON news_capstone_db.* TO 'news_user'@'localhost';
```

For quick local testing without MariaDB installed, set `USE_SQLITE=1` to
fall back to SQLite instead.

### Migrate and run

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Visiting `/admin/` lets you manage users, publishers, articles, and
newsletters directly.
## 1a. Setup (Docker alternative)

Instead of a local venv + MariaDB, you can run the app in Docker (uses SQLite):

```bash
docker build -t news_capstone .
docker run -p 8000:8000 news_capstone
```

In a separate terminal, create a superuser:

```bash
docker exec -it $(docker ps -q -f ancestor=news_capstone) python manage.py createsuperuser
```

Then visit `http://localhost:8000` (or your forwarded Codespaces URL).
## 2. Roles & groups

Three groups — **Reader**, **Editor**, **Journalist** — are created
automatically after `migrate` (see `news/signals.py:create_roles_and_permissions`,
hooked to Django's `post_migrate` signal), each with the permissions
specified in the brief. When a `CustomUser` is saved, a signal
(`assign_user_to_role_group`) puts them in the group matching their `role`
field. Reader-only fields (`subscriptions_publishers`,
`subscriptions_journalists`) are cleared automatically if a user's role
changes away from Reader.

## 3. Article approval workflow (Option 1 chosen: Django signals)

`news/signals.py` uses a `pre_save`/`post_save` pair on `Article` to detect
the exact "not approved -> approved" transition (so re-saving an already
approved article doesn't re-notify anyone):

- **Email**: subscribers of the article's publisher (or of the journalist,
  for independent articles) are emailed via `django.core.mail.send_mail`.
  Console backend by default (emails print to the terminal) — switch
  `EMAIL_BACKEND` to SMTP and set real credentials for production.
- **X (Twitter) post**: posts to the X API via `requests`, gated behind
  `X_POST_ENABLED` and `X_BEARER_TOKEN` settings so it's a no-op (and safe
  to run/mark) without real API credentials.

## 4. REST API

Base path: `/api/`

| Method | Endpoint | Access |
|---|---|---|
| GET | `/api/articles/` | any authenticated user — approved articles |
| GET | `/api/articles/subscribed/` | reader — approved articles from their subscriptions |
| GET | `/api/articles/<id>/` | authenticated (visibility rules per role) |
| POST | `/api/articles/` | journalist only |
| PUT/PATCH | `/api/articles/<id>/` | editor (any article) / journalist (own article only); only editors may change `approved` |
| DELETE | `/api/articles/<id>/` | editor (any) / journalist (own) |
| POST | `/api/token/`, `/api/login/` | obtain a DRF auth token (`{"username", "password"}`) |
| GET/POST/... | `/api/newsletters/`, `/api/publishers/`, `/api/users/` | supporting resources |

Authenticate requests with `Authorization: Token <token>`.

## 5. Tests

```bash
python manage.py test news
```

23 automated tests cover: role→group assignment and permissions, the
approval-signal email/X behaviour (mocked), and the REST API — per-role
authenticated access, subscribed-content filtering, journalist create,
editor approve/update/delete, and ownership restrictions on journalist
edits — plus token auth. `USE_SQLITE=1 python manage.py test news` runs
them without a MariaDB server.

## 6. Project layout

```
news_project/     settings, root urls
news/
  models.py        CustomUser, Publisher, Article, Newsletter
  signals.py        group/permission bootstrap, role assignment, approval workflow
  permissions.py     DRF permission classes
  serializers.py      DRF serializers
  api_views.py          DRF viewsets (Article/Newsletter/Publisher/User)
  api_urls.py             /api/ routes
  views.py, urls.py         web views/routes (register, articles, review queue, newsletters)
  forms.py                   registration/article/newsletter/subscription forms
  templates/news/              Bootstrap-styled templates
  tests/                        automated test suite
```
