"""
Tests for the admin blueprint.
"""
import pytest
from tests.conftest import make_user


def _login_json(client, email, password):
    resp = client.post("/auth/login", json={"email": email, "password": password})
    return resp.json["access_token"]


def _auth_headers(token):
    return {"Cookie": f"access_token_cookie={token}"}


class TestAdminRequired:
    def test_admin_routes_require_admin_role(self, client, db):
        """A regular user must not access /admin/*."""
        regular_user = make_user(db, email="regular@example.com", password="pass1234", role="user")
        token = _login_json(client, "regular@example.com", "pass1234")
        resp = client.get("/admin/stats", headers=_auth_headers(token))
        assert resp.status_code == 403

    def test_admin_can_access_routes(self, client, db):
        """Admin user can access /admin/stats."""
        admin = make_user(db, email="admin@example.com", password="pass1234", role="admin")
        token = _login_json(client, "admin@example.com", "pass1234")
        resp = client.get("/admin/stats", headers=_auth_headers(token))
        assert resp.status_code == 200


class TestStats:
    def test_stats_returns_correct_counts(self, client, db):
        from app.models import Conversion
        from datetime import datetime, timezone

        admin = make_user(db, email="adm@example.com", password="pass1234", role="admin")
        user1 = make_user(db, email="u1@example.com", password="pass1234", role="user")
        user2 = make_user(db, email="u2@example.com", password="pass1234", role="user")

        c1 = Conversion(
            user_id=user1.id,
            original_filename="a.docx",
            file_size_bytes=1000,
            status="success",
        )
        c2 = Conversion(
            user_id=user2.id,
            original_filename="b.docx",
            file_size_bytes=2000,
            status="failed",
        )
        db.session.add_all([c1, c2])
        db.session.commit()

        token = _login_json(client, "adm@example.com", "pass1234")
        resp = client.get("/admin/stats", headers={
            **_auth_headers(token),
            "Accept": "application/json",
        })
        data = resp.json
        assert data["total_users"] == 3  # admin + 2 users
        assert data["total_conversions"] == 2
        assert data["failed_count"] == 1


class TestUsers:
    def test_users_list(self, client, db):
        admin = make_user(db, email="ad@example.com", password="pass1234", role="admin")
        make_user(db, email="usr1@example.com", password="pass1234")
        make_user(db, email="usr2@example.com", password="pass1234")

        token = _login_json(client, "ad@example.com", "pass1234")
        resp = client.get("/admin/users", headers=_auth_headers(token))
        assert resp.status_code == 200
        assert b"usr1@example.com" in resp.data
        assert b"usr2@example.com" in resp.data

    def test_search_user_by_email(self, client, db):
        admin = make_user(db, email="ad@example.com", password="pass1234", role="admin")
        make_user(db, email="alice@example.com", password="pass1234")
        make_user(db, email="bob@example.com", password="pass1234")

        token = _login_json(client, "ad@example.com", "pass1234")
        resp = client.get("/admin/users?q=alice", headers=_auth_headers(token))
        assert b"alice@example.com" in resp.data
        assert b"bob@example.com" not in resp.data


class TestToggleUser:
    def test_admin_can_deactivate_user(self, client, db):
        admin = make_user(db, email="admin@example.com", password="pass1234", role="admin")
        user = make_user(db, email="victim@example.com", password="pass1234")
        assert user.is_active

        token = _login_json(client, "admin@example.com", "pass1234")
        resp = client.post(
            f"/admin/users/{user.id}",
            headers=_auth_headers(token),
            follow_redirects=True,
        )
        assert resp.status_code == 200

        db.session.refresh(user)
        assert not user.is_active

    def test_admin_cannot_deactivate_self(self, client, db):
        admin = make_user(db, email="selfadmin@example.com", password="pass1234", role="admin")
        token = _login_json(client, "selfadmin@example.com", "pass1234")
        resp = client.post(
            f"/admin/users/{admin.id}",
            headers=_auth_headers(token),
            follow_redirects=True,
        )
        assert resp.status_code == 200
        db.session.refresh(admin)
        assert admin.is_active  # should remain active


class TestConversions:
    def test_admin_sees_all_conversions(self, client, db):
        from app.models import Conversion

        admin = make_user(db, email="admin@example.com", password="pass1234", role="admin")
        u1 = make_user(db, email="u1@example.com", password="pass1234")
        u2 = make_user(db, email="u2@example.com", password="pass1234")

        c1 = Conversion(
            user_id=u1.id, original_filename="doc1.docx", file_size_bytes=1000, status="success"
        )
        c2 = Conversion(
            user_id=u2.id, original_filename="doc2.docx", file_size_bytes=2000, status="failed"
        )
        db.session.add_all([c1, c2])
        db.session.commit()

        token = _login_json(client, "admin@example.com", "pass1234")
        resp = client.get("/admin/conversions", headers=_auth_headers(token))
        assert b"doc1.docx" in resp.data
        assert b"doc2.docx" in resp.data

    def test_admin_can_filter_by_status(self, client, db):
        from app.models import Conversion

        admin = make_user(db, email="admin@example.com", password="pass1234", role="admin")
        u = make_user(db, email="u@example.com", password="pass1234")
        c1 = Conversion(
            user_id=u.id, original_filename="success.docx", file_size_bytes=1000, status="success"
        )
        c2 = Conversion(
            user_id=u.id, original_filename="fail.docx", file_size_bytes=2000, status="failed"
        )
        db.session.add_all([c1, c2])
        db.session.commit()

        token = _login_json(client, "admin@example.com", "pass1234")
        resp = client.get("/admin/conversions?status=success", headers=_auth_headers(token))
        assert b"success.docx" in resp.data
        assert b"fail.docx" not in resp.data
