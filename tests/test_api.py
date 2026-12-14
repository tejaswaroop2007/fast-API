import pytest
from fastapi.testclient import TestClient

from app import rate_limit
from app.main import app
from app.security import create_access_token

PASSWORD = "correct horse 1"
NEW_USER = {"email": "b@example.com", "name": "B", "password": PASSWORD}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("USERS_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("JWT_SECRET", "test-secret-test-secret-test-secret")
    # The limit keeps its counts in memory, so clear them for each test.
    rate_limit.limiter.reset_all()
    with TestClient(app) as test_client:
        yield test_client


def register(client, email="ada@example.com", name="Ada", password=PASSWORD):
    return client.post(
        "/auth/register", json={"email": email, "name": name, "password": password}
    )


def login(client, email="ada@example.com", password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def token_for(client, email="ada@example.com", password=PASSWORD):
    return login(client, email, password).json()["access_token"]


@pytest.fixture()
def auth(client):
    register(client)
    return {"Authorization": f"Bearer {token_for(client)}"}


def test_health_is_open(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_user(client):
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["email"] == "ada@example.com"
    assert body["name"] == "Ada"
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_email(client):
    assert register(client).status_code == 201
    response = register(client, email="ADA@example.com", name="Ada 2")
    assert response.status_code == 409
    assert response.json() == {"detail": "email already exists"}


def test_register_short_password(client):
    assert register(client, password="short").status_code == 422


def test_register_invalid_email(client):
    assert register(client, email="not-an-email").status_code == 422


def test_register_empty_name(client):
    assert register(client, name="").status_code == 422


def test_register_blank_name(client):
    assert register(client, name="   ").status_code == 422


def test_register_password_over_72_bytes(client):
    # 40 characters that need 2 bytes each are 80 bytes for bcrypt.
    assert register(client, password="\u00e9" * 40).status_code == 422


def test_register_password_of_72_bytes(client):
    assert register(client, password="a" * 72).status_code == 201


def test_login_returns_token(client):
    register(client)
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 3600
    assert body["access_token"]


def test_login_wrong_password(client):
    register(client)
    response = login(client, password="wrong password")
    assert response.status_code == 401
    assert response.json() == {"detail": "invalid email or password"}
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_unknown_email(client):
    assert login(client, email="ghost@example.com").status_code == 401


def test_login_blocks_after_many_failures(client):
    register(client)
    for _ in range(rate_limit.MAX_FAILURES):
        assert login(client, password="wrong password").status_code == 401
    blocked = login(client)
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "too many failed logins, try again later"}
    assert int(blocked.headers["retry-after"]) > 0
    # The right password does not help while the block lasts.
    assert login(client).status_code == 429


def test_login_success_clears_failures(client):
    register(client)
    for _ in range(rate_limit.MAX_FAILURES - 1):
        assert login(client, password="wrong password").status_code == 401
    assert login(client).status_code == 200
    for _ in range(rate_limit.MAX_FAILURES - 1):
        assert login(client, password="wrong password").status_code == 401
    assert login(client).status_code == 200


def test_limiter_block_ends_after_the_wait():
    now = [1000.0]
    limiter = rate_limit.LoginLimiter(clock=lambda: now[0])
    key = "1.2.3.4|ada@example.com"
    for _ in range(rate_limit.MAX_FAILURES):
        assert limiter.retry_after(key) == 0
        limiter.register_failure(key)
    assert limiter.retry_after(key) == rate_limit.BLOCK_SECONDS
    now[0] += rate_limit.BLOCK_SECONDS - 1
    assert limiter.retry_after(key) > 0
    now[0] += 1
    assert limiter.retry_after(key) == 0


def test_reads_need_token(client):
    register(client)
    assert client.get("/users").status_code == 401
    assert client.get("/users/1").status_code == 401
    assert client.get("/users/99").status_code == 401


def test_list_and_get_with_token(client, auth):
    assert client.get("/users", headers=auth).json()[0]["email"] == "ada@example.com"
    assert client.get("/users/1", headers=auth).status_code == 200
    assert client.get("/users/99", headers=auth).status_code == 404


def test_create_user_needs_token(client):
    response = client.post("/users", json=NEW_USER)
    assert response.status_code == 401


def test_create_user_bad_token(client):
    response = client.post(
        "/users", json=NEW_USER, headers={"Authorization": "Bearer nope"}
    )
    assert response.status_code == 401


def test_create_user_with_token(client, auth):
    response = client.post("/users", json=NEW_USER, headers=auth)
    assert response.status_code == 201
    assert login(client, email="b@example.com").status_code == 200


def test_patch_needs_token(client, auth):
    assert client.patch("/users/1", json={"name": "X"}).status_code == 401
    response = client.patch("/users/1", json={"name": "Ada L"}, headers=auth)
    assert response.status_code == 200
    assert response.json()["name"] == "Ada L"


def test_patch_changes_only_sent_fields(client, auth):
    created = client.get("/users/1", headers=auth).json()
    response = client.patch(f"/users/{created['id']}", json={"name": "Ada L"}, headers=auth)
    body = response.json()
    assert body["email"] == created["email"]
    assert body["created_at"] == created["created_at"]


def test_patch_empty_body_keeps_user(client, auth):
    created = client.get("/users/1", headers=auth).json()
    response = client.patch(f"/users/{created['id']}", json={}, headers=auth)
    assert response.status_code == 200
    assert response.json()["name"] == created["name"]


def test_patch_to_taken_email(client, auth):
    register(client, email="a@example.com", name="A")
    response = client.patch("/users/1", json={"email": "a@example.com"}, headers=auth)
    assert response.status_code == 409


def test_patch_other_user_forbidden(client, auth):
    other = register(client, email="b@example.com", name="B").json()
    response = client.patch(f"/users/{other['id']}", json={"name": "Hacked"}, headers=auth)
    assert response.status_code == 403
    assert client.get(f"/users/{other['id']}", headers=auth).json()["name"] == "B"


def test_patch_unknown_user_forbidden(client, auth):
    assert client.patch("/users/99", json={"name": "Ghost"}, headers=auth).status_code == 403


def test_delete_needs_token(client, auth):
    assert client.delete("/users/1").status_code == 401
    assert client.get("/users/1", headers=auth).status_code == 200


def test_delete_own_user(client, auth):
    assert client.delete("/users/1", headers=auth).status_code == 204
    # The token of a deleted user is no good any more.
    assert client.delete("/users/1", headers=auth).status_code == 401
    assert login(client).status_code == 401


def test_delete_other_user_forbidden(client, auth):
    other = client.post("/users", json=NEW_USER, headers=auth).json()
    assert client.delete(f"/users/{other['id']}", headers=auth).status_code == 403
    assert client.get(f"/users/{other['id']}", headers=auth).status_code == 200


def test_expired_token_is_rejected(client, auth):
    token = create_access_token(1, expires_minutes=-1)
    response = client.delete("/users/1", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_token_of_deleted_user_is_rejected(client, auth):
    assert client.delete("/users/1", headers=auth).status_code == 204
    assert client.delete("/users/1", headers=auth).status_code == 401


def test_start_without_secret(tmp_path, monkeypatch):
    monkeypatch.setenv("USERS_DB_PATH", str(tmp_path / "no-secret.db"))
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        with TestClient(app):
            pass


def test_start_with_short_secret(tmp_path, monkeypatch):
    monkeypatch.setenv("USERS_DB_PATH", str(tmp_path / "short.db"))
    monkeypatch.setenv("JWT_SECRET", "too-short")
    with pytest.raises(RuntimeError):
        with TestClient(app):
            pass
