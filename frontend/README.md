# Users frontend

A responsive page that manages users through the FastAPI backend in this repo.
Plain HTML, CSS and JavaScript. There is no build step and no dependency.

The API address is `http://127.0.0.1:8000`.

## Files

| File | Job |
| --- | --- |
| `index.html` | Signed-out forms (log in, create account) and signed-in panels (my profile, all users) |
| `styles.css` | Layout, colours, responsive rules |
| `app.js` | Calls the API, keeps the token, draws the views |

## Run it

1. Set the signing key and start the backend in the repo root. The API stops
   if `JWT_SECRET` is missing or shorter than 32 characters:

   ```bash
   export JWT_SECRET="a-long-random-value-of-32-chars-or-more"
   .venv/Scripts/python -m uvicorn app.main:app --reload
   ```

2. Serve this folder in a second terminal:

   ```bash
   .venv/Scripts/python -m http.server 3000 --bind 127.0.0.1 --directory frontend
   ```

3. Open `http://127.0.0.1:3000` in the browser.

## What the page does

| Action | API call |
| --- | --- |
| Create account | `POST /auth/register`, then `POST /auth/login` |
| Log in | `POST /auth/login` |
| See every user | `GET /users` with the token |
| Change own name or email | `PATCH /users/{id}` with the token |
| Delete own account | `DELETE /users/{id}` with the token |
| Check the backend | `GET /health` (the badge in the header) |

- The token stays in `localStorage` under `users.token`, so a reload keeps you
  logged in. "Log out" removes it.
- The page reads the user id from the token payload (`sub`) and then calls
  `GET /users/{id}` for the profile.
- The backend answers 401 for `GET /users` and `GET /users/{id}` without a
  token, because emails are private.
- A 401 answer ends the session and shows the log-in form.
- The backend sends the reasons for a duplicate email (409) and bad input (422).
  The page shows them as they are.

## Browser cache

`index.html` loads `styles.css?v=4` and `app.js?v=4`. The number makes the
browser fetch the new files after an edit. Raise the number in both links when
you change the CSS or the script, then reload the page.

## CORS

`app/main.py` allows any `http://localhost` or `http://127.0.0.1` origin on any
port, so the page works from port 3000. The methods are `GET`, `POST`, `PATCH`,
`DELETE` and the headers `Authorization` and `Content-Type`. Change that rule
before you host the page on a real domain.
