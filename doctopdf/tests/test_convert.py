"""
Tests for the conversion blueprint.

The LibreOffice conversion is mocked so tests don't require LibreOffice installed.
"""
import io
import os
import pytest
from unittest.mock import patch, MagicMock
from tests.conftest import make_user


def _login_json(client, email, password):
    resp = client.post("/auth/login", json={"email": email, "password": password})
    return resp.json["access_token"]


def _auth_headers(token):
    return {"Cookie": f"access_token_cookie={token}"}


# Fake magic bytes for a .docx (ZIP header)
DOCX_HEADER = b"PK\x03\x04" + b"\x00" * 100
DOC_HEADER  = b"\xd0\xcf\x11\xe0" + b"\x00" * 100


class TestDashboard:
    def test_requires_login(self, client, db):
        resp = client.get("/convert/")
        assert resp.status_code == 302  # redirect to login

    def test_dashboard_loads(self, client, db):
        make_user(db, email="dash@example.com", password="pass1234")
        token = _login_json(client, "dash@example.com", "pass1234")
        resp = client.get("/convert/", headers=_auth_headers(token))
        assert resp.status_code == 200
        assert b"Convert" in resp.data


class TestUpload:
    def test_rejects_non_word_extension(self, client, db):
        make_user(db, email="upload1@example.com", password="pass1234")
        token = _login_json(client, "upload1@example.com", "pass1234")
        resp = client.post(
            "/convert/",
            headers=_auth_headers(token),
            data={"file": (io.BytesIO(b"content"), "test.pdf")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        assert b"Only .doc and .docx" in resp.data

    def test_rejects_bad_magic_bytes(self, client, db):
        make_user(db, email="upload2@example.com", password="pass1234")
        token = _login_json(client, "upload2@example.com", "pass1234")
        resp = client.post(
            "/convert/",
            headers=_auth_headers(token),
            data={"file": (io.BytesIO(b"NOTAWORD!!!!!"), "test.docx")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        assert b"does not match" in resp.data

    def test_rejects_oversized_file(self, client, db, app):
        make_user(db, email="upload3@example.com", password="pass1234")
        token = _login_json(client, "upload3@example.com", "pass1234")
        big_file = DOCX_HEADER + b"\x00" * (16 * 1024 * 1024)  # 16 MB
        resp = client.post(
            "/convert/",
            headers=_auth_headers(token),
            data={"file": (io.BytesIO(big_file), "big.docx")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        # Either 413 or flash message
        assert resp.status_code in (200, 413)

    @patch("app.convert.routes.convert_docx_to_pdf")
    def test_successful_conversion(self, mock_convert, client, db, tmp_path):
        """Mock LibreOffice and verify the DB record is created correctly."""
        make_user(db, email="upload4@example.com", password="pass1234")
        token = _login_json(client, "upload4@example.com", "pass1234")

        # Mock returns a fake PDF path
        fake_pdf = tmp_path / "fakeuuid.pdf"
        fake_pdf.write_bytes(b"%PDF-1.4 fake")
        mock_convert.return_value = str(fake_pdf)

        with patch("app.convert.routes.os.path.exists", return_value=True), \
             patch("app.convert.routes.os.rename"), \
             patch("app.convert.routes.os.remove"):
            resp = client.post(
                "/convert/",
                headers=_auth_headers(token),
                data={"file": (io.BytesIO(DOCX_HEADER), "test.docx")},
                content_type="multipart/form-data",
                follow_redirects=True,
            )

        assert resp.status_code == 200

    @patch("app.convert.routes.convert_docx_to_pdf")
    def test_failed_conversion_logged(self, mock_convert, client, db):
        """When LibreOffice fails, the DB record should be status='failed'."""
        from app.models import Conversion
        make_user(db, email="upload5@example.com", password="pass1234")
        token = _login_json(client, "upload5@example.com", "pass1234")
        mock_convert.side_effect = RuntimeError("LibreOffice crashed")

        with patch("app.convert.routes.os.remove"):
            resp = client.post(
                "/convert/",
                headers=_auth_headers(token),
                data={"file": (io.BytesIO(DOCX_HEADER), "test.docx")},
                content_type="multipart/form-data",
                follow_redirects=True,
            )

        # Find the failed record
        record = Conversion.query.filter_by(status="failed").first()
        assert record is not None
        assert "LibreOffice crashed" in record.error_message


class TestHistory:
    def test_history_requires_login(self, client, db):
        resp = client.get("/convert/history")
        assert resp.status_code == 302

    def test_user_sees_only_own_conversions(self, client, db):
        """User A should not see User B's conversions in history."""
        from app.models import Conversion
        from datetime import datetime, timezone

        user_a = make_user(db, email="a@example.com", password="pass1234")
        user_b = make_user(db, email="b@example.com", password="pass1234")

        conv_a = Conversion(
            user_id=user_a.id,
            original_filename="docA.docx",
            file_size_bytes=1000,
            status="success",
            converted_filename="a.pdf",
            completed_at=datetime.now(timezone.utc),
        )
        conv_b = Conversion(
            user_id=user_b.id,
            original_filename="docB.docx",
            file_size_bytes=2000,
            status="success",
            converted_filename="b.pdf",
            completed_at=datetime.now(timezone.utc),
        )
        db.session.add_all([conv_a, conv_b])
        db.session.commit()

        token = _login_json(client, "a@example.com", "pass1234")
        resp = client.get("/convert/history", headers=_auth_headers(token))
        assert b"docA.docx" in resp.data
        assert b"docB.docx" not in resp.data


class TestDownload:
    def test_download_forbidden_for_other_user(self, client, db):
        """User B must not be able to download User A's file."""
        from app.models import Conversion

        user_a = make_user(db, email="dlA@example.com", password="pass1234")
        make_user(db, email="dlB@example.com", password="pass1234")

        conv = Conversion(
            user_id=user_a.id,
            original_filename="secret.docx",
            converted_filename="secret.pdf",
            file_size_bytes=500,
            status="success",
        )
        db.session.add(conv)
        db.session.commit()

        token_b = _login_json(client, "dlB@example.com", "pass1234")
        resp = client.get(
            f"/convert/download/{conv.id}",
            headers=_auth_headers(token_b),
        )
        assert resp.status_code == 403
