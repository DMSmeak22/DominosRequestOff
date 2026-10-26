# Delivery and optional deployment

The capstone currently runs locally with SQLite. Public hosting is outside the current delivery scope; no deployed application has been claimed or verified. Keep SQLite unless actual hosting requirements justify changing it.

## Local delivery

Follow [README.md](../README.md) for Python dependencies, migrations, initial General Manager setup, and role permissions. Deliver [USER_DOCUMENTATION.md](USER_DOCUMENTATION.md) to store users and [IT_DOCUMENTATION.md](IT_DOCUMENTATION.md) to the maintainer. The current inventory and remaining plan are in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md). Install `requirements-dev.txt`, then run the available Django checks and tests:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test --noinput
```

On macOS/Linux use `.venv/bin/python` in place of the PowerShell interpreter path. The latest local run passed 69 Django tests, including 23 account tests. Where the locally retained editor regression file exists and Node is installed, run it directly without npm dependencies:

```sh
node --test scripts/tests/editor-snapping.test.js
```

The six local editor checks passed during the October 25 documentation verification. Node is only a development verification tool; production serves plain JavaScript assets with no frontend build step. The historical 105 Django/13 editor test runs are not reproducible from the current checkout. Test files and Node manifests remain subject to the existing local Git exclusions, so record which tests the delivered checkout actually contains. Do not run `npm ci`/`npm test` unless the corresponding manifests and suite are available. Reproducible CI requires an explicit decision about publishing excluded files.

The delivered account workflow includes the standalone Forgot password? help page, GM password resets, and deletion-only account removal. Employee Management shows **Edit · Reset Password · Delete** with matching text-link styles; the actor's own row uses Change Password. Deactivation/reactivation controls and the deactivation endpoint are removed. Existing inactive flags and archived history are preserved, and these workflow changes require no database migration. Supply the store URL, General Manager contact, and IT escalation channel in the user guide before rollout.

Targeted Chrome verification completed for the account-action layout and reset-form navigation; it did not change a live password or delete a live account. Complete the broader walkthrough in [BROWSER_ACCEPTANCE.md](BROWSER_ACCEPTANCE.md) on desktop, tablet, and phone. Client/instructor approval, remaining screenshots, and physical-device checks are still pending.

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

After any future deployment, verify HTTPS/host handling, login/logout, the separate password-help page, authorized GM resets, confirmed deletion/history, rejected former deactivation URLs, CSRF-protected forms, employee and assistant permissions, generation, explicit publication, midnight closing, static files, and persistence across a restart. Verify backup restoration and repeat device acceptance against the actual deployed URL. A local check is not evidence of a deployed application passing these steps.
