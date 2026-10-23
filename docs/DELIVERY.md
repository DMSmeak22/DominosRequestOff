# Delivery and optional deployment

The capstone currently runs locally with SQLite. Public hosting is outside the current delivery scope; no deployed application has been claimed or verified. Keep SQLite unless actual hosting requirements justify changing it.

## Local delivery

Follow README.md for Python dependencies, migrations, initial general-manager setup, role permissions, and scheduling workflow. The current inventory and remaining plan are in `IMPLEMENTATION_STATUS.md`. In the development checkout with the locally retained test suites and Node manifests, install `requirements-dev.txt`, then run the Django suite and development-only editor tests:

```powershell
.\.venv\Scripts\python.exe manage.py test --noinput
npm.cmd ci --ignore-scripts
npm.cmd test
```

Node.js 22.18 or newer is used for editor tests. Node and jsdom are development tools only; production serves the plain JavaScript files through Django's static assets. The local dependency lockfile records tested JavaScript dependency versions. The full tests and Node manifests are excluded from Git under the existing local-only policy, so a fresh clone cannot reproduce the complete 105/13 test runs. A future CI setup requires an explicit decision about publishing those files. Every clone can run Django system and migration checks.

Complete the walkthrough in BROWSER_ACCEPTANCE.md on desktop, tablet, and phone. Client/instructor approval and actual screenshots remain required acceptance evidence.

## Opt-in deployment settings

`configFiles.production` is separate from the local development configuration. It forces DEBUG off and refuses startup without a strong secret and explicit hosts. It enables HTTPS redirection and secure session/CSRF cookies. It defines `STATIC_ROOT` for collected assets. Set configuration through the host's environment:

- `DJANGO_SETTINGS_MODULE=configFiles.production`
- `DJANGO_SECRET_KEY`: a unique random secret, at least 50 characters. Do not put the value in Git.
- `DJANGO_ALLOWED_HOSTS`: actual hostnames, comma separated, without schemes or wildcards.
- `DJANGO_DB_PATH`: persistent SQLite storage outside disposable application releases.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: exact HTTPS origins only if the hosting arrangement requires them.
- `DJANGO_TRUST_PROXY_HTTPS=true`: only if the trusted proxy sets X-Forwarded-Proto and strips spoofed client headers. Otherwise leave disabled.

HSTS defaults to one hour. Subdomain coverage and preload default off because they require domain-wide HTTPS decisions. Django's deployment check will warn about those two choices until the domain owner explicitly enables `DJANGO_HSTS_INCLUDE_SUBDOMAINS` and `DJANGO_HSTS_PRELOAD`. Do not enable preload solely to silence a warning.

Before releasing, back up persistent data, validate migrations on a copy, run `manage.py check --deploy --settings=configFiles.production`, apply migrations, and run `manage.py collectstatic --noinput --settings=configFiles.production`. Configure a production WSGI/ASGI server and HTTPS/static-file serving on the selected host; `runserver` is for development. A host/server has not been selected or configured in this work.

After any future deployment, verify HTTPS/host handling, login/logout, CSRF-protected forms, employee and assistant permissions, generation, explicit publication, midnight closing, static files, and persistence across a restart. Verify backup restoration and repeat device acceptance against the actual deployed URL. A local check is not evidence of a deployed application passing these steps.
