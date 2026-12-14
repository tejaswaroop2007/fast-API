# AGENTS.md — coding rules for this project

This repo is a FastAPI + SQLite backend (`app/`), a plain HTML/CSS/JS frontend
(`frontend/`) and tests (`tests/`). Read this file before you change code.
`PLAN.md` holds the design. This file holds the rules.

## 0. Non-negotiable rules

1. Do only what the task asks. No extra pages, routes, dependencies, tests or
   refactors.
2. Keep the layers. Fix the layer that is wrong, not another one.
3. Never commit secrets, `.db` files, `.venv/` or tokens.
4. Never change the scope of a public API response without saying so.
5. Every change must pass the checks in section 7 before you report it done.

## 1. Shape of the code

| File | Holds | Must not hold |
| --- | --- | --- |
| `app/main.py` | routes, status codes, HTTP errors | SQL, hashing, schema DDL |
| `app/schemas.py` | Pydantic models, field validation | HTTP errors, SQL |
| `app/repository.py` | SQL only, one function per query | `HTTPException`, FastAPI imports |
| `app/db.py` | connection, schema, `get_conn` | business logic |
| `app/security.py` | passwords, JWT, dependencies | SQL strings (call the repository) |
| `frontend/app.js` | fetch calls, DOM drawing | business rules that the API owns |

Rules:

- Routes never write SQL. The repository never raises `HTTPException`.
- A new table or column goes in `app/db.py` `SCHEMA` and needs a migration path
  for old files (see the `password_hash` `ALTER TABLE` example).
- A new endpoint goes in `app/main.py`, with a Pydantic model in
  `app/schemas.py` when it takes or returns a body.

## 2. FastAPI rules

- Type every path, query and body parameter. Do not accept raw `dict` bodies.
- Set `response_model` on every route that returns data, and `status_code`
  where 200 is not correct (for example `201` for create, `204` for delete).
- Raise `HTTPException` with a status constant from `fastapi.status`, never a
  bare number.
- Error bodies are `{"detail": "<lowercase message>"}`. Use the module
  constants (`NOT_FOUND`, `EMAIL_TAKEN`, `BAD_CREDENTIALS`) instead of new
  literal strings.
- Auth goes through `Depends(security.get_current_user)`. For a route that
  does not use the user object, put it in `dependencies=[...]`.
- An owner-only change calls `security.require_owner(user_id, current_user)`
  before any database write.
- Do not add `async def` to a route that runs a blocking `sqlite3` call. Keep
  those handlers plain `def`.
- Never return `password_hash`, `password` or the full token in a response.
  The `User` model is the only shape for a user.
- Add a route in this order: schema, repository function, route, test.

## 3. SQLite and data rules

- Parameterized SQL only: `?` placeholders with a tuple of values. String
  formatting of values into SQL is a bug, even in a test.
- Column names in an `UPDATE` come from a fixed allowlist (`COLUMNS`), never
  from the request body.
- Keep `email` unique and `COLLATE NOCASE`. Uniqueness is the database's job,
  so catch `sqlite3.IntegrityError` and answer `409`.
- Timestamps are ISO 8601 UTC strings written with `_now()`, with
  `timespec="seconds"`. Do not use local time.
- Commit inside the repository function that changes data.
- Enable `PRAGMA foreign_keys = ON` for every connection; `db.connect()` does it.
- The database path comes from `USERS_DB_PATH`. Tests must set it to a
  `tmp_path` file and must never touch `users.db`.
- No ORM, no new database library. Use the standard `sqlite3` module.

## 4. Security rules

- `JWT_SECRET` has no default. Keep the startup check that refuses a missing or
  short key. Do not weaken `MIN_SECRET_LENGTH`.
- Passwords go through `security.hash_password` and `security.verify_password`.
  Never log a password, a hash or a token. Never compare passwords with `==`.
- Keep bcrypt's 72-byte limit enforced in `schemas.py`.
- Keep the dummy-hash check on login, so a known and an unknown email take the
  same time.
- A new auth rule needs a test that shows the rejected case (401 or 403).
- CORS stays limited to `localhost` and `127.0.0.1`. Do not set
  `allow_origins=["*"]`, and do not enable credentials with a wildcard.

## 5. Frontend rules

- Plain HTML, CSS and JavaScript. No framework, no bundler, no npm package.
- Serve the folder with a static server. The page talks to
  `http://127.0.0.1:8000`. Do not hard-code another host.
- All network calls go through the `api()` helper. Do not call `fetch` for API
  data anywhere else (the `/health` badge may use it).
- Show the server's error text. Do not replace a 409 or 422 message with a
  generic one.
- A 401 with a token ends the session through `endSession()`. Do not leave a
  dead token in `localStorage`.
- Put user or server text in `textContent`. Do not build HTML from data with
  `innerHTML`.
- Every form input has a `<label for>`. A validation hint uses `hidden` and
  `aria-describedby`; it does not only change colour.
- Layout must work at 320 px and at desktop width. Use the existing CSS
  variables and `styles.css`; add no CSS framework.
- When you change `styles.css` or `app.js`, raise the `?v=` number on both
  links in `index.html`.
- Keep the token in `localStorage` under `users.token`. Do not put it in the URL.

## 6. Style rules

- Python 3, 4-space indent, double quotes, type hints on public functions.
- Names are short and clear: `user_id`, not `uid`; `payload`, not `data`.
- One function does one job. Keep routes under about 20 lines; move work to a
  helper or the repository.
- Piecewise comments explain *why*, not *what*. No commented-out code.
- JavaScript: `const` by default, `let` when it changes, no `var`. Use
  `async/await`, and always handle the error path.
- Do not reformat files you did not change. Keep the diff small.

## 7. Checks before you report done

Run from the repo root with the project venv:

```bash
.venv/Scripts/python -m pytest -q
```

- Backend change: the full test file must pass. Add a test for a new rule or a
  fixed bug. Do not weaken an assertion to make a test pass.
- Frontend change: start the API and the static server, then use the page. If
  you cannot view it, say so and name what the user must check.
- Schema change: run the tests, then start the app once against a copy of an
  old database file and check that the migration path runs.
- Report what you ran, what passed, and what you could not check. Do not say
  "works" when you only ran a build.

## 8. Never do

- Push, deploy or reset unless the user asks.
- Delete or rewrite `users.db`.
- Add a dependency without a reason in `requirements.txt` and a line in
  `PLAN.md`.
- Change an endpoint path, status code or error message that the frontend or a
  test depends on, without updating both.
- Catch `Exception` to hide a failure.

## 9. Skills

- `.agents/skills/architect/SKILL.md` — design the schema and API contract
  first. Use it before a data model or endpoint change.
- `.agents/skills/qa-tester/SKILL.md` — run pytest and check every endpoint and
  UI flow. Use it before you report the work done.
