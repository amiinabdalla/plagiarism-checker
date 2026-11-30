# Essential Upgrade — installation and test guide

This is an upgrade package, not a standalone repo. Based on compare_save_update.zip. Keep the existing extract.py, similarity.py, preprocess.py, webcheck.py, requirements.txt and tests. Requires current compare_scores() API, Flask >=3 and psycopg2. No new pip packages.

## 1. Backup and staging
- Backup GitHub and Supabase (securely, including any document contents). Create GitHub branch `feature/auth-dashboard` from the current working main branch.
- Use a separate Supabase project/database and local Flask or separate Render staging service. Do not switch the production service to the feature branch before supervisor approval and testing. Free-tier availability may limit a second service/project; use local Flask if needed.
- Do not copy real student documents into a test database without authorization.

## 2. Supabase
- Open the development Supabase SQL Editor > New query. Paste all of migration.sql and Run. It creates users and scan_history, creates documents only if missing and adds nullable user_id. Existing documents are preserved, with NULL owner for older records. RLS enabled and anon/authenticated direct table privileges revoked. The Flask server needs its existing trusted database connection, with appropriate table privileges. Do not use an anon key as DATABASE_URL.
- Never run migration against production before backup and approval. If users/scan_history already exist with another schema, stop and reconcile before deploying.

## 3. GitHub files
Replace root app.py, add root auth.py, add migration.sql and INSTALL_SO.md (optional in repo). Replace templates/index.html; add templates/layout.html, account.html, dashboard.html and admin.html. Keep the rest of the repo. Commit on the feature branch. Do not put passwords, database URLs or SECRET_KEY in GitHub.

## 4. Render or local
- In staging Render Environment set DATABASE_URL to the development DB connection string and SECRET_KEY to a unique cryptographically random secret. Generate locally: `python -c "import secrets; print(secrets.token_hex(32))"`. Keep private. Use a different key for production. Existing start command: `gunicorn app:app --workers 1 --threads 1 --timeout 180`. Keep existing performance variables. ADMIN_KEY is no longer used; the old /clear route is removed. Secure cookies enabled by default.
- Local only: install existing requirements, set DATABASE_URL and SECRET_KEY in your shell, set LOCAL_HTTP=1 (never in public Render), then `python app.py`. Never expose local HTTP to the public internet.
- Staging service must deploy the feature branch, not main. Existing requirements need Flask>=3.0 and psycopg2-binary; no extra dependency needed.

## 5. Admin setup
Register your own email through /register (all new registrations are student). In the development SQL Editor, replace the sample email with the exact registered email, then run:

```sql
UPDATE public.users SET role = 'admin' WHERE email = 'your-email@example.com';
SELECT id, full_name, email, role, active FROM public.users WHERE email = 'your-email@example.com';
```

Log out then login; admin lands on /admin. Never offer public role selection. Only the trusted database operator promotes admins. Admin can disable student accounts and delete individual corpus records. No bulk clear. Admins cannot disable other admins through the app.

## 6. Test before approval/deployment
- Register two test accounts, reject short/mismatched passwords and duplicate email; login correct/incorrect; logout; anonymous / redirects to login.
- Student A cannot access /admin or student B's /history/<id>/report (403/404). A POST without CSRF must fail. Disable student A from admin then verify access ends on next request.
- Compare two distinct texts without save: history increases, documents unchanged. Repeat with save: two new documents; repeat again: zero new. Internet Check still works, optional text saving. Previous identical text is deduplicated globally; it is not reassigned to a new user. Old documents have no owner.
- Verify saved titles/owner IDs in SQL Editor and that other users' corpus filenames are hidden in Internet Check. History stores filename/score/date and metrics automatically, not full text. Previous reports download as TXT summaries; full highlighted PDF/TXT remains available immediately after each scan. Existing report export was not replaced.
- Test 1/3/5/10 MiB each file, compare accuracy and latency with baseline. Ensure 11 MiB rejected. Check logs and DB counts. Authentication/history add DB work, so speed must be remeasured.
- Verify no password hashes or raw document bodies are returned by dashboard/admin routes. Test malicious filename/text escaping, session cookie flags, and access control. Review the existing highlight() and webcheck() implementations separately before public use.

## Scope and limitations
Login is mandatory for scans (no guest mode in this version), reflecting the request for every scanner to have an account. This is a change from the earlier hybrid proposal; confirm with supervisor. Google Analytics removed from the updated index to minimize third-party tracking. Existing web search may still send excerpts to search providers. Global corpus sharing is opt-in. Account history is automatic and disclosed. Email verification, password reset, self-service account deletion, full historic reports, IP-level rate limiting and comprehensive production security testing are not included. Basic account lockout, scrypt hashing, CSRF and DB-backed role checks included. Admin displays latest 100 users/documents; student history latest 100. No lecturer role. Use test data until privacy and retention policies are approved.

Validation performed in packaging environment: Python compilation and Jinja template parsing only. Flask/Werkzeug/psycopg2 not installed there, so no runtime or live DB tests performed. Do not claim production ready until tests pass. No deployment performed.
