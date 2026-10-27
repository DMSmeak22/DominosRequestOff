# Delivery and optional deployment

The capstone currently runs locally with SQLite. Public hosting is outside the current delivery scope; no deployed application has been claimed or verified. Keep SQLite unless actual hosting requirements justify changing it.

## Local delivery

Follow [README.md](../README.md) for Python dependencies, migrations, initial General Manager setup, and role permissions. Deliver [USER_DOCUMENTATION.md](USER_DOCUMENTATION.md) to store users and [IT_DOCUMENTATION.md](IT_DOCUMENTATION.md) to the maintainer. The [capstone completion record](capstone/RUBRIC_TRACKER.md) records all 14 requirements as complete. This is the final documentation as of October 26, 2026. Install `requirements-dev.txt`, then run the available Django checks and tests:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test --noinput
```

On macOS/Linux use `.venv/bin/python` in place of the PowerShell interpreter path. Where the locally retained editor regression file exists and Node is installed, run it directly without npm dependencies:

```sh
node --test scripts/tests/editor-snapping.test.js
```

Final verification on October 26, 2026 passed **115 Django tests**, **six editor regression checks**, Django system checks, and model/migration consistency checks. Node is only a development verification tool; production serves plain JavaScript assets with no frontend build step. Test files and Node manifests remain subject to the existing local Git exclusions, so a fresh clone may discover fewer tests. Do not run `npm ci`/`npm test` unless the corresponding manifests and suite are available.

The delivered account workflow includes the standalone Forgot password? help page, GM password resets, and deletion-only account removal. Employee Management shows **Edit · Reset Password · Delete** with matching text-link styles; the actor's own row uses Change Password. Deactivation/reactivation controls and the deactivation endpoint are removed. Existing inactive flags and archived history are preserved, and these workflow changes require no database migration. Supply the store URL, General Manager contact, and IT escalation channel in the user guide before rollout.

The final requirement review and Dylan's testing confirmations are recorded in the [capstone completion record](capstone/RUBRIC_TRACKER.md); its points are self-assessed, not an instructor-awarded grade. Targeted Chrome verification also covered the account-action layout and reset-form navigation. Use [BROWSER_ACCEPTANCE.md](BROWSER_ACCEPTANCE.md) for regression checks after future changes. Detailed per-device results and screenshots are not included in this checkout.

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
