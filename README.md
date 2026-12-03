# Abi-Stand

Deine EduPage-Noten, jeden Tag abgeholt und nach den DIA-Regeln der Deutschen Schule Bratislava
zur Abiturnote hochgerechnet. Jede Schülerin und jeder Schüler meldet sich mit dem eigenen
EduPage-Login an; jedes Konto sieht nur die eigenen Noten.

## What it does

- **Sign in with EduPage.** The server logs in to EduPage with what the student types. If EduPage
  accepts it, the account exists. Its id is the school plus EduPage's own user id, so the same
  student always lands in the same account.
- **Daily sync.** Once a day after 16:00 (Bratislava time) the server reads every account's grades
  page (`/znamky/`), one account after another with a pause between them. Read only: nothing is
  ever sent to EduPage. A refused password is never tried again; that account stops syncing until
  its student signs in anew, so a changed password cannot lock an EduPage account.
- **The DIA rules** (`app/rules.py`): 36 of 44 half-years (E I), the 5 exams (E II), the grade
  table, all conditions. Slowakisch counts in the 36 like any subject and can be the foreign
  language with all 4 half-years; it is never a DIA exam, and the Slovak Maturita is shown as a
  sixth exam worth 0. Sources are listed at the top of the file.
- **Your own corrections win.** Edits, own grades, report-card and expected grades are stored apart
  from what EduPage sends, so a sync never overwrites them.

## Run it

Python 3.10 or newer.

```
pip install -r requirements.txt
python -m pytest -q
python -m app                    # http://127.0.0.1:8020
```

For plain-http testing on your own computer set `ABI_INSECURE_COOKIE=1`, otherwise the browser
drops the session cookie.

### Settings (environment)

| Variable | Default | Meaning |
|---|---|---|
| `ABI_DATA` | `./data` | database (`abi.sqlite3`) and the secret key |
| `ABI_SECRET_KEY` | `<ABI_DATA>/secret.key` | Fernet key that encrypts the stored EduPage passwords |
| `ABI_HOST`, `ABI_PORT` | `127.0.0.1`, `8020` | where the server listens |
| `ABI_TRUST_PROXY` | off | `1` behind Cloudflare: the client address for the sign-in limit comes from `CF-Connecting-IP` |
| `ABI_INSECURE_COOKIE` | off | `1` only for http on localhost |

### Public address with Cloudflare Tunnel (like Schoolhelp)

1. Run the app on the PC: `ABI_TRUST_PROXY=1 python -m app` (keep `ABI_HOST=127.0.0.1`).
2. Add a hostname to the existing tunnel, e.g. `abi.labeltranslator.com` -> `http://127.0.0.1:8020`.
3. Start it with the computer (Task Scheduler on Windows, launchd on a Mac), like the Schoolhelp server.

Back up `data/abi.sqlite3`. Keep `secret.key` out of any backup that leaves the machine: without
it the stored passwords cannot be read, and with it they can.

## Security notes

- EduPage passwords are stored encrypted (Fernet). The key sits on the same machine, so this
  protects copies of the database, not a compromised server. Students can stop the sync (the
  password is deleted at once) or delete their whole account in **Konto**.
- Session cookies are random, `HttpOnly`, `Secure`, `SameSite=Lax`; only their SHA-256 is stored.
- Changes need a JSON request from the same origin. Strict Content-Security-Policy, no third-party
  scripts, fonts or trackers.
- Sign-in attempts are limited (5 per address per 10 minutes, 120 per hour in total), so the page
  cannot be used to test stolen passwords against EduPage.

## Not verified yet

The EduPage answer format comes from `edupage-api` and Schoolhelp's EduPage reader. The teachers'
weighted **categories** (Klausuren / SoMi) are read from any table whose name contains `kategor`;
that name has not been checked against a real answer. Every sync keeps the raw answer in the
`raw` document, so the mapping can be fixed without asking anybody to sign in again.

## Code

| Path | What |
|---|---|
| `app/rules.py` | the DIA rules, pure functions |
| `app/grades.py` | a user's documents and `compute()`, everything the page shows |
| `app/edupage.py` | EduPage sign-in, grades page, parsing |
| `app/sync.py` | signing in, the daily run |
| `app/db.py`, `app/vault.py` | SQLite storage, the password key and session tokens |
| `app/server.py` | the HTTP API and the page |
| `web/` | the page (no build step) |
