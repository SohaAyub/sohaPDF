"""
Tests for the auth blueprint:  register / login / logout / me
"""
import pytest
from tests.conftest import make_user, login


class TestRegister:
    def test_register_success(self, client, db):
        resp = client.post(
            "/auth/register",
            data={
                "email": "new@example.com",
                "password": "strongpass",
                "full_name": "New User",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200

    def test_register_duplicate_email(self, client, db):
        make_user(db, email="dup@example.com")
        resp = client.post(
            "/auth/register",
            data={
                "email": "dup@example.com",
                "password": "strongpass",
                "full_name": "Another User",
            },
        )
        assert resp.status_code in (409, 200)   # 200 if follow_redirects, 409 direct
        assert b"already exists" in resp.data or resp.status_code == 409

    def test_register_short_password(self, client, db):
        resp = client.post(
            "/auth/register",
            data={"email": "x@x.com", "password": "short", "full_name": "X"},
        )
        assert resp.status_code == 422

    def test_register_invalid_email(self, client, db):
        resp = client.post(
            "/auth/register",
            data={"email": "not-an-email", "password": "password123", "full_name": "X"},
        )
        assert resp.status_code == 422

    def test_register_json(self, client, db):
        resp = client.post(
            "/auth/register",
            json={
                "email": "json@example.com",
                "password": "password123",
                "full_name": "JSON User",
            },
        )
        assert resp.status_code == 201
        assert resp.json["message"]


class TestLogin:
    def test_login_success(self, client, db):
        make_user(db, email="user@example.com", password="pass1234")
        resp = client.post(
            "/auth/login",
            data={"email": "user@example.com", "password": "pass1234"},
            follow_redirects=True,
        )
        assert resp.status_code == 200

    def test_login_wrong_password(self, client, db):
        make_user(db, email="user2@example.com", password="correct")
        resp = client.post(
            "/auth/login",
            data={"email": "user2@example.com", "password": "wrong"},
        )
        assert resp.status_code == 401

    def test_login_unknown_email(self, client, db):
        resp = client.post(
            "/auth/login",
            data={"email": "nobody@example.com", "password": "anything"},
        )
        assert resp.status_code == 401

    def test_login_inactive_user(self, client, db):
        make_user(db, email="inactive@example.com", password="pass1234", is_active=False)
        resp = client.post(
            "/auth/login",
            data={"email": "inactive@example.com", "password": "pass1234"},
        )
        assert resp.status_code == 403

    def test_login_json(self, client, db):
        make_user(db, email="json_login@example.com", password="pass1234")
        resp = client.post(
            "/auth/login",
            json={"email": "json_login@example.com", "password": "pass1234"},
        )
        assert resp.status_code == 200
        data = resp.json
        assert "access_token" in data
        assert "refresh_token" in data


class TestMe:
    def test_me_requires_auth(self, client, db):
        resp = client.get("/auth/me")
        # Should redirect to login (no valid JWT cookie)
        assert resp.status_code in (302, 401)

    def test_me_returns_profile(self, client, db):
        make_user(db, email="me@example.com", password="pass1234")
        resp = client.post(
            "/auth/login",
            json={"email": "me@example.com", "password": "pass1234"},
        )
        token = resp.json["access_token"]
        resp2 = client.get(
            "/auth/me",
            headers={"Cookie": f"access_token_cookie={token}"},
        )
        assert resp2.status_code == 200
        assert resp2.json["email"] == "me@example.com"
