# Users API — architecture plan

## Goal

One HTTP service that stores users: create, list, read, update, delete.
Login comes later. No passwords are stored in this phase.

## Stack

- Python 3 with FastAPI: routing, request validation, OpenAPI docs.
- Uvicorn: the server process.
- SQLite through the standard `sqlite3` module. No ORM, no extra service.

## Shape

```
client ──HTTP──> uvicorn ──> FastAPI app ──> repository ──> SQLite file
                                  │
                                  └─ Pydantic schemas (input and output)
```

One process. One database file. The file path comes from `USERS_DB_PATH`
(default `users.db`), so tests and deploy can point it elsewhere.

## Files

| File | Job |
| --- | --- |
| `app/main.py` | App object, lifespan (creates the schema), HTTP routes |
| `app/schemas.py` | Pydantic models for input and output |
| `app/repository.py` | SQL statements only; no HTTP knowledge |
| `app/db.py` | Connection handling, schema, dependency for routes |
| `requirements.txt` | Dependencies |

Layers: routes validate the input, the repository touches the database.
Routes never write SQL; the repository never raises HTTP errors.

## Data model

Table `users`:

| Column | Type | Rule |
| --- | --- | --- |
| `id` | INTEGER | primary key, autoincrement |
| `email` | TEXT | not null, unique, case-insensitive |
| `name` | TEXT | not null |
| `created_at` | TEXT | ISO 8601 UTC, set on insert |
| `updated_at` | TEXT | ISO 8601 UTC, set on insert and update |

## Endpoints

| Method | Path | Auth | Result |
| --- | --- | --- | --- |
| GET | `/health` | open | `{"status": "ok"}` |
| POST | `/auth/register` | open | 201 plus the new user |
| POST | `/auth/login` | open | 200 plus an access token, or 401 |
| POST | `/users` | token | 201 plus the new user |
| GET | `/users` | token | 200 plus a list |
| GET | `/users/{id}` | token | 200 plus one user, or 404 |
| PATCH | `/users/{id}` | token, owner only | 200 plus the changed user, 403 if not the owner, `404` |
| DELETE | `/users/{id}` | token, owner only | 204, 403 if not the owner, or 404 |

`PATCH` changes only the fields that are sent.

## Errors

- 422: invalid body (FastAPI validates it and answers with a list of fields).
- 404: no user with that id.
- 403: the token names a different user than the one in the path.
- 409: email already used by another user.
- 404 and 409 use the body `{"detail": "<message>"}`.

## Security

- Passwords are stored only as a bcrypt hash in `users.password_hash`.
- `POST /auth/login` checks the password and returns a signed JWT (HS256),
  valid for 60 minutes. The token names the user in the `sub` claim.
- `POST /users`, `PATCH /users/{id}` and `DELETE /users/{id}` need the header
  `Authorization: Bearer <token>`. A missing, bad, expired or deleted-user
  token gets 401 with `WWW-Authenticate: Bearer`.
- The signing key comes from the `JWT_SECRET` env var. There is no default: the
  app refuses to start when it is missing or shorter than 32 characters. Set a
  long random value before you start the app.
- Reads (`GET /users`, `GET /users/{id}`) also need a token, because the list
  holds private data (emails).
- A token can change or delete only the user named in its `sub` claim. Any other
  target gets 403.
- `POST /auth/login` answers in the same time for a known and an unknown
  email, so the time does not show which emails exist.
- `POST /auth/login` counts wrong passwords for one client address and one
  email (`app/rate_limit.py`). After 5 failures in 5 minutes the pair is
  blocked for 15 minutes and gets 429 with `Retry-After`. A good password
  clears the count. The count lives in process memory.
- Passwords can be at most 72 bytes, the limit of bcrypt. Longer input gets
  422, so bcrypt never cuts a password in secret.
- Names must hold at least one character that is not a space.
- Email uniqueness is enforced by the database, so two requests cannot create
  the same email.
- Old database files get the `password_hash` column added on startup. Users
  from before this change have no password and cannot log in.

## Next steps

1. Add an admin role if some users must change other users.
2. Add token refresh and logout (revocation) if needed.
3. Add pagination to `GET /users` when the table grows.
4. Move the login limit to a shared store if the API runs more than one worker.
