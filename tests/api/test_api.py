import json


def register_user(client, username="test-user", email="test@example.com"):
    return client.post(
        "/api/v1/auth/register",
        json={"username": username, "email": email, "password": "strong-password-123"},
    )


def login_user(client, username="test-user"):
    response = client.post(
        "/api/v1/auth/login",
        data={"username": username, "password": "strong-password-123"},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_register_and_login(client):
    response = register_user(client)

    assert response.status_code == 201
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]
    assert client.post(
        "/api/v1/auth/login",
        data={"username": "test-user", "password": "strong-password-123"},
    ).status_code == 200


def test_registration_rejects_duplicate_username_or_email(client):
    assert register_user(client).status_code == 201
    duplicate_username = register_user(client, email="another@example.com")
    duplicate_email = register_user(client, username="another-user")

    assert duplicate_username.status_code == 409
    assert duplicate_email.status_code == 409


def test_registration_validates_user_fields(client):
    short_password = client.post(
        "/api/v1/auth/register",
        json={"username": "valid-user", "email": "valid@example.com", "password": "short"},
    )
    extra_field = client.post(
        "/api/v1/auth/register",
        json={
            "username": "valid-user",
            "email": "valid@example.com",
            "password": "strong-password-123",
            "admin": True,
        },
    )

    assert short_password.status_code == 422
    assert extra_field.status_code == 422

    invalid_email = client.post(
        "/api/v1/auth/register",
        json={"username": "valid-user", "email": "not-an-email", "password": "strong-password-123"},
    )
    assert invalid_email.status_code == 422


def test_login_errors_are_unauthorized(client):
    register_user(client)
    unknown_user = client.post(
        "/api/v1/auth/login",
        data={"username": "missing-user", "password": "strong-password-123"},
    )
    wrong_password = client.post(
        "/api/v1/auth/login",
        data={"username": "test-user", "password": "incorrect-password"},
    )

    assert unknown_user.status_code == 401
    assert wrong_password.status_code == 401
    assert unknown_user.json()["detail"] == "Incorrect username or password"


def test_protected_endpoint_rejects_missing_token(client):
    response = client.post(
        "/api/v1/predictions/contracts",
        json={"company_description": "software development"},
    )

    assert response.status_code == 401


def test_contract_prediction_and_user_scoped_listing(client):
    register_user(client)
    headers = login_user(client)
    created = client.post(
        "/api/v1/predictions/contracts",
        json={"company_description": "software development"},
        headers=headers,
    )

    assert created.status_code == 201
    assert created.json() == {"status": "Prediction created and saved"}
    response = client.get("/api/v1/predictions", headers=headers)

    assert response.status_code == 200
    assert response.json()["user_creator"] == "test-user"
    assert response.json()["predictions"][0]["prediction"] == [
        {"name": "Test contract", "similarity": 0.9}
    ]


def test_probability_rejects_non_positive_budget(client):
    register_user(client)
    response = client.post(
        "/api/v1/predictions/probability",
        json={"contract_name": "Test contract", "user_budget": 0},
        headers=login_user(client),
    )

    assert response.status_code == 422


def test_cache_miss_falls_back_to_database(client, redis_client):
    register_user(client)
    headers = login_user(client)
    redis_client.flushall()

    response = client.get("/api/v1/predictions", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"user_creator": "test-user", "predictions": []}


def test_cache_identity_must_match_jwt_subject(client, redis_client):
    register_user(client)
    headers = login_user(client)
    token = headers["Authorization"].removeprefix("Bearer ")
    redis_client.set(f"user:{token}", json.dumps({"username": "other-user", "user_id": 999}))

    response = client.get("/api/v1/predictions", headers=headers)

    assert response.status_code == 200
    assert response.json()["user_creator"] == "test-user"


def test_users_cannot_read_or_delete_each_others_predictions(client):
    register_user(client, username="owner-user", email="owner@example.com")
    owner_headers = login_user(client, username="owner-user")
    create_response = client.post(
        "/api/v1/predictions/contracts",
        json={"company_description": "software development"},
        headers=owner_headers,
    )
    prediction_id = client.get("/api/v1/predictions", headers=owner_headers).json()["predictions"][0]["id"]

    register_user(client, username="other-user", email="other@example.com")
    other_headers = login_user(client, username="other-user")
    other_predictions = client.get("/api/v1/predictions", headers=other_headers)
    other_delete = client.delete(f"/api/v1/predictions/{prediction_id}", headers=other_headers)
    owner_predictions = client.get("/api/v1/predictions", headers=owner_headers)

    assert create_response.status_code == 201
    assert other_predictions.json()["predictions"] == []
    assert other_delete.status_code == 404
    assert len(owner_predictions.json()["predictions"]) == 1


def test_delete_missing_prediction_returns_not_found(client):
    register_user(client)
    response = client.delete("/api/v1/predictions/999", headers=login_user(client))

    assert response.status_code == 404
    assert response.json()["detail"] == "Prediction not found"


def test_owner_can_delete_prediction(client):
    register_user(client)
    headers = login_user(client)
    client.post(
        "/api/v1/predictions/contracts",
        json={"company_description": "software development"},
        headers=headers,
    )
    prediction_id = client.get("/api/v1/predictions", headers=headers).json()["predictions"][0]["id"]

    response = client.delete(f"/api/v1/predictions/{prediction_id}", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"status": "Prediction deleted"}