## Project quickstart - oensiee

This project was configured to use a global `templates/` folder and a global `static/` folder.

Layout (project root):

- templates/        # global templates (e.g., templates/base.html, templates/core/index.html)
- static/           # development static files (css/, js/, images/)
- staticfiles/      # target for `collectstatic` (production)
- media/            # user-uploaded files (MEDIA_ROOT)

Development

1. Create a virtualenv and install Django (if not done):
   python -m venv .venv; .\.venv\Scripts\Activate; pip install -r requirements.txt

2. Run Django system checks:
   python manage.py check

3. Run development server:
   python manage.py runserver

4. To collect static files for production:
   python manage.py collectstatic

Notes

- Settings adjusted in `oensiee/settings.py`:
  - `TEMPLATES[0]['DIRS']` includes `BASE_DIR / 'templates'`.
  - `STATICFILES_DIRS` includes `BASE_DIR / 'static'`.
  - `STATIC_ROOT` set to `BASE_DIR / 'staticfiles'`.
  - `MEDIA_ROOT` set to `BASE_DIR / 'media'` and `MEDIA_URL` to `/media/`.

- During development (DEBUG=True) static and media are served by Django automatically from the `static/` and `media/` folders.

If you want additional app-specific templates, keep them under each app's `templates/` folder and set `APP_DIRS = True` (already enabled).

## WhiteNoise (serving static in production)
---------------------------------------

This project is configured to use WhiteNoise to serve static files in production.

- `whitenoise` is listed in `requirements.txt`.
- `whitenoise.middleware.WhiteNoiseMiddleware` is added to `MIDDLEWARE` in `oensiee/settings.py`.
- `STATICFILES_STORAGE` is set to `whitenoise.storage.CompressedManifestStaticFilesStorage`.

How to prepare static files for production:

1. Install dependencies: pip install -r requirements.txt
2. Collect static files: python manage.py collectstatic
3. Deploy the app — WhiteNoise will serve files from `STATIC_ROOT` when running under a WSGI server.

Note: For production performance, consider serving large static assets from a CDN or object storage (S3) and use a proper web server config for caching headers.