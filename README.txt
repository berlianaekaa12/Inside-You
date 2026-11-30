INSIDE YOU 2.0 — development build
Python 3.9+ (standard library), HTML/CSS/JS, SQLite. No pip dependencies.
Run from this directory: python server.py (Windows: py server.py). Open http://127.0.0.1:8000. Do not open index.html directly.
Create a user via Sign in > Create account (password minimum 10 characters).
Admin setup before first launch (PowerShell):
$env:ADMIN_EMAIL='admin@example.com'
$env:ADMIN_PASSWORD='replace-with-a-long-unique-password'
py server.py
macOS/Linux: ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='replace-with-a-long-unique-password' python3 server.py
Admin account is created only if email does not already exist. Use a separate account. No default credentials.
Data stored in private.sqlite3, not served as static file. Old browser localStorage journals remain in browser; no automatic migration. Back up database securely. Status visible after refresh/sign in; no WhatsApp delivery.
Design decisions: account required for personal data; counseling 18+ pending safeguarding policy; WIB daily reminder; SQLite for local development. Counselor profile unavailable until real information supplied. Quiz is reflection only, not validated psychological assessment. Quran excerpts and translations are draft, require authoritative verification before release. Do not deploy with real sensitive data until HTTPS, rate limiting, encryption at rest, privacy/retention policy, counselor verification, security review and browser/accessibility testing are completed. Server binds loopback only. No real counseling provider connected.
