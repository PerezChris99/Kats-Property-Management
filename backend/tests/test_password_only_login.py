from conftest import create_user


def test_password_login_succeeds_without_a_verification_code(app):
    user = create_user("password-only@kats.test", "OWNER")
    client = app.test_client()

    response = client.post("/api/v1/auth/login", json={
        "email": user.email,
        "password": "ValidPassword123!",
    })

    assert response.status_code == 200, response.json
    assert response.json["user"]["id"] == user.id
    assert response.json["user"]["role"] == "OWNER"


def test_authenticator_endpoints_are_no_longer_registered(app):
    client = app.test_client()

    response = client.get("/api/v1/auth/mfa/status")

    assert response.status_code == 404
