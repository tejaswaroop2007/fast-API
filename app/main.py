import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware

from . import rate_limit, repository, security
from .db import get_conn, init_db
from .schemas import LoginRequest, Token, User, UserCreate, UserUpdate

EMAIL_TAKEN = "email already exists"
NOT_FOUND = "user not found"
BAD_CREDENTIALS = "invalid email or password"
TOO_MANY_FAILURES = "too many failed logins, try again later"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Stop at startup when the signing key is missing or weak.
    security.secret()
    init_db()
    yield


app = FastAPI(title="Users API", version="0.2.0", lifespan=lifespan)

# The frontend is served from its own local port (for example 5500).
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)



@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _create_user(conn: sqlite3.Connection, payload: UserCreate) -> dict:
    try:
        return repository.create_user(
            conn, payload.email, payload.name, security.hash_password(payload.password)
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_TAKEN) from None


@app.post("/auth/register", response_model=User, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, conn: sqlite3.Connection = Depends(get_conn)):
    return _create_user(conn, payload)


@app.post("/auth/login", response_model=Token)
def login(
    payload: LoginRequest,
    request: Request,
    conn: sqlite3.Connection = Depends(get_conn),
):
    key = rate_limit.key_for(
        request.client.host if request.client else None, payload.email
    )
    wait = rate_limit.limiter.retry_after(key)
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            TOO_MANY_FAILURES,
            headers={"Retry-After": str(wait)},
        )
    credentials = repository.get_credentials(conn, payload.email)
    password_hash = credentials["password_hash"] if credentials else None
    # Check a hash even when the email is unknown (see security.verify_password),
    # so the answer time does not show which emails exist.
    password_ok = security.verify_password(payload.password, password_hash)
    if credentials is None or not password_ok:
        rate_limit.limiter.register_failure(key)
        raise security.unauthorized(BAD_CREDENTIALS)
    rate_limit.limiter.reset(key)
    return {
        "access_token": security.create_access_token(credentials["id"]),
        "token_type": "bearer",
        "expires_in": security.EXPIRES_MINUTES * 60,
    }


@app.post("/users", response_model=User, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    conn: sqlite3.Connection = Depends(get_conn),
    current_user: dict = Depends(security.get_current_user),
):
    return _create_user(conn, payload)


# The user list holds private data (emails), so reads need a token too.
@app.get(
    "/users",
    response_model=list[User],
    dependencies=[Depends(security.get_current_user)],
)
def list_users(conn: sqlite3.Connection = Depends(get_conn)):
    return repository.list_users(conn)


@app.get(
    "/users/{user_id}",
    response_model=User,
    dependencies=[Depends(security.get_current_user)],
)
def get_user(user_id: int, conn: sqlite3.Connection = Depends(get_conn)):
    user = repository.get_user(conn, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return user


@app.patch("/users/{user_id}", response_model=User)
def update_user(
    user_id: int,
    payload: UserUpdate,
    conn: sqlite3.Connection = Depends(get_conn),
    current_user: dict = Depends(security.get_current_user),
):
    security.require_owner(user_id, current_user)
    changes = payload.model_dump(exclude_unset=True)
    try:
        user = repository.update_user(conn, user_id, changes)
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_TAKEN)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return user


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    conn: sqlite3.Connection = Depends(get_conn),
    current_user: dict = Depends(security.get_current_user),
):
    security.require_owner(user_id, current_user)
    if not repository.delete_user(conn, user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
