from urllib.parse import urlparse, parse_qs


def register_and_verify(client, email: str, password: str = "StrongPassword!123"):
    response = client.post(
        "/api/v1/auth/register", json={"email": email, "password": password}
    )
    assert response.status_code == 201
    assert response.json()["email_verified"] is False
    verification_url = client.sent_messages[-1]["url"]
    token = parse_qs(urlparse(verification_url).query)["token"][0]
    verified = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verified.status_code == 200
    return password


def login(client, email: str, password: str):
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth(token: str):
    return {"Authorization": f"Bearer {token}"}


def test_email_verification_required_and_one_time(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "new@example.com", "password": "StrongPassword!123"},
    )
    denied = client.post(
        "/api/v1/auth/login",
        data={"username": "new@example.com", "password": "StrongPassword!123"},
    )
    assert denied.status_code == 403

    token = parse_qs(urlparse(client.sent_messages[-1]["url"]).query)["token"][0]
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 400
    assert login(client, "new@example.com", "StrongPassword!123")


def test_tenant_isolation_for_profiles_jobs_and_exports(client):
    password = register_and_verify(client, "alice@example.com")
    alice_token = login(client, "alice@example.com", password)
    bob_password = register_and_verify(client, "bob@example.com")
    bob_token = login(client, "bob@example.com", bob_password)

    client.put(
        "/api/v1/profile",
        headers=auth(alice_token),
        json={"full_name": "Alice Example", "location": "Vienna"},
    )
    client.put(
        "/api/v1/profile",
        headers=auth(bob_token),
        json={"full_name": "Bob Example", "location": "Graz"},
    )
    client.post(
        "/api/v1/jobs",
        headers=auth(alice_token),
        json={"title": "AI Engineer", "company": "Alice Corp"},
    )
    client.post(
        "/api/v1/jobs",
        headers=auth(bob_token),
        json={"title": "Data Scientist", "company": "Bob Corp"},
    )

    alice_jobs = client.get("/api/v1/jobs", headers=auth(alice_token)).json()
    bob_jobs = client.get("/api/v1/jobs", headers=auth(bob_token)).json()
    assert [job["company"] for job in alice_jobs] == ["Alice Corp"]
    assert [job["company"] for job in bob_jobs] == ["Bob Corp"]

    assert client.get("/api/v1/profile", headers=auth(alice_token)).json()["full_name"] == "Alice Example"
    assert client.get("/api/v1/profile", headers=auth(bob_token)).json()["full_name"] == "Bob Example"
    assert client.get("/api/v1/users/me/export", headers=auth(alice_token)).json()["jobs"][0]["company"] == "Alice Corp"
    assert client.get("/api/v1/users/me/export", headers=auth(bob_token)).json()["jobs"][0]["company"] == "Bob Corp"


def test_password_reset_revokes_existing_access_tokens(client):
    password = register_and_verify(client, "reset@example.com")
    old_access_token = login(client, "reset@example.com", password)

    client.post(
        "/api/v1/auth/request-password-reset",
        json={"email": "reset@example.com"},
    )
    reset_url = client.sent_messages[-1]["url"]
    reset_token = parse_qs(urlparse(reset_url).query)["token"][0]
    response = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "AnotherStrong!456"},
    )
    assert response.status_code == 200
    assert client.get("/api/v1/users/me", headers=auth(old_access_token)).status_code == 401
    assert login(client, "reset@example.com", "AnotherStrong!456")


def test_account_export_and_confirmed_deletion(client):
    password = register_and_verify(client, "delete@example.com")
    token = login(client, "delete@example.com", password)
    headers = auth(token)

    exported = client.get("/api/v1/users/me/export", headers=headers)
    assert exported.status_code == 200
    assert exported.json()["account"]["email"] == "delete@example.com"

    wrong_password = client.request(
        "DELETE", "/api/v1/users/me", headers=headers, json={"password": "wrong"}
    )
    assert wrong_password.status_code == 400

    deleted = client.request(
        "DELETE", "/api/v1/users/me", headers=headers, json={"password": password}
    )
    assert deleted.status_code == 204
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401
