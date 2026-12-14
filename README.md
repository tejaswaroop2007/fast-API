# Users API

A small HTTP service that stores users, with password login and JWT tokens.
It has a FastAPI backend, a SQLite database and a plain HTML frontend.

The architecture and the design choices are in [PLAN.md](PLAN.md).
The frontend has its own notes in [frontend/README.md](frontend/README.md).

## What it does

- Register and log in with an email and password.
- List all users and read one user. These reads need a token too, because the
  list holds private data.
- Change and delete your own account. The API refuses changes to other users.
- Tokens last 60 minutes.

## Requirements

- Python 3.10 or newer
- Git

## Get the code

```bash
git clone https://github.com/tejaswaroop2007/fast-API.git
cd fast-API
```

## Install

Run these commands in the repository root.

```bash
# 1. Create a virtual environment.
python -m venv .venv

# 2. Install the dependencies. On Windows, use .venv/Scripts/ instead of .venv/bin/.
.venv/bin/python -m pip install -r requirements.txt -r requirements-dev.txt
```

`requirements.txt` holds the runtime packages: FastAPI, Uvicorn,
`email-validator`, `bcrypt` and `PyJWT`.
`requirements-dev.txt` holds the test packages: `pytest` and `httpx`.

## Set the signing key

The API signs tokens with the key in the `JWT_SECRET` environment variable.
There is no default key. The API stops at startup if the key is missing or
shorter than 32 characters.

```bash
# Git Bash, macOS, Linux
export JWT_SECRET="a-long-random-value-of-32-chars-or-more"
```

```powershell
# PowerShell, this terminal only
$env:JWT_SECRET = "a-long-random-value-of-32-chars-or-more"
```

Make a key with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep the key out of Git. Do not put it in a file that is tracked.

## Run the backend

```bash
# Windows
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# macOS, Linux
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- API: <http://127.0.0.1:8000>
- Interactive docs: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

The database file is `users.db` in the current folder. To use another path, set
`USERS_DB_PATH`. The app creates the table on startup.

## Run the frontend

Open a second terminal, in the repository root:

```bash
.venv/Scripts/python -m http.server 3000 --bind 127.0.0.1 --directory frontend
```

Then open <http://127.0.0.1:3000>.

There is no build step and no dependency. The page calls the API at
`http://127.0.0.1:8000`, so start the backend first. The badge in the page
header shows "API online" when the backend answers.

## Endpoints

| Method | Path | Auth | Result |
| --- | --- | --- | --- |
| GET | `/health` | open | `{"status": "ok"}` |
| POST | `/auth/register` | open | 201 plus the new user |
| POST | `/auth/login` | open | 200 plus an access token, 401, or 429 after many failures |
| POST | `/users` | token | 201 plus the new user |
| GET | `/users` | token | 200 plus a list |
| GET | `/users/{id}` | token | 200 plus one user, or 404 |
| PATCH | `/users/{id}` | token, own user | 200, 403 if not the owner, or 404 |
| DELETE | `/users/{id}` | token, own user | 204, 403 if not the owner, or 404 |

Send the token as `Authorization: Bearer <token>`.

Try it with `curl`:

```bash
curl -s http://127.0.0.1:8000/health

curl -s -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"ada@example.com","name":"Ada","password":"correct horse 1"}'

# Save the token from the login answer.
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"ada@example.com","password":"correct horse 1"}' \
  | python -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

curl -s -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/users
```

## Run the tests

```bash
.venv/Scripts/python -m pytest -q
```

On macOS or Linux, use `.venv/bin/python`. The tests use a temporary database,
so they do not touch `users.db`.

## Project layout

```
app/
  main.py        routes and startup
  schemas.py     input and output models
  repository.py  SQL only
  db.py          connection, schema, dependency
  security.py    password hash, token, owner check
  rate_limit.py  count of failed logins
frontend/
  index.html     the page
  app.js         API calls and views
  styles.css     layout and colours
tests/
  test_api.py    the test suite
```

## Login limit

A wrong password is counted for one client address and one email.
After 5 wrong passwords in 5 minutes, that pair gets no answer but 429 for
15 minutes. The answer has a `Retry-After` header with the seconds to wait.
A good password clears the count.

The count is kept in the memory of the process. A restart clears it, and each
worker process keeps its own count.

## Security

- Passwords are stored only as a bcrypt hash. The API never sends back a
  password, a hash or the full token.
- Passwords can be at most 72 bytes, the limit of bcrypt. Longer input gets
  422, so bcrypt never cuts a password without telling you.
- A name must hold at least one character that is not a space.
- Login takes the same time for a known and an unknown email, so the time does
  not show which emails exist.
- A token names its user in the `sub` claim. It can change or delete only that
  user. Any other target gets 403. A token of a deleted user gets 401.
- The database keeps `email` unique and case-insensitive, so `Ada@example.com`
  and `ada@example.com` are one account. A second request with the same email
  gets 409.
- The signing key has no default. See [Set the signing key](#set-the-signing-key).

## Notes before deploy

- Any logged-in user can read the whole user list.
- The CORS rule allows any `localhost` or `127.0.0.1` origin. Change it before
  you host the page on a real address.
- Put the API behind HTTPS. A token travels in clear text over plain HTTP.
