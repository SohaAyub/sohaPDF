"""
Conversion blueprint routes — all require a valid JWT.

  GET  /convert/            → dashboard (upload form)
  POST /convert/            → upload + convert
  GET  /convert/history     → user's own conversion history (paginated)
  GET  /convert/download/<id> → stream the PDF with ownership check
"""
import os
import uuid
import logging
from datetime import datetime, timezone

from flask import (
    render_template, redirect, url_for, request,
    flash, send_file, abort, jsonify, current_app,
)
from flask_jwt_extended import jwt_required, get_jwt_identity

from ..extensions import db, limiter
from ..models import Conversion, User
from .converter import (
    convert_docx_to_pdf, allowed_extension, validate_magic_bytes,
)
from . import convert_bp

logger = logging.getLogger(__name__)


def _get_current_user() -> User:
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        abort(403)
    return user


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
@convert_bp.route("/", methods=["GET"])
@jwt_required()
def dashboard():
    user = _get_current_user()
    recent = (
        Conversion.query
        .filter_by(user_id=user.id)
        .order_by(Conversion.created_at.desc())
        .limit(5)
        .all()
    )
    return render_template("dashboard.html", user=user, recent=recent)


# --------------------------------------------------------------------------- #
# Upload + convert
# --------------------------------------------------------------------------- #
@convert_bp.route("/", methods=["POST"])
@jwt_required()
@limiter.limit("20 per hour")
def upload_and_convert():
    user = _get_current_user()

    if "file" not in request.files:
        flash("No file selected.", "danger")
        return redirect(url_for("convert.dashboard"))

    file = request.files["file"]
    if not file or file.filename == "":
        flash("No file selected.", "danger")
        return redirect(url_for("convert.dashboard"))

    # ── Extension check ──────────────────────────────────────────────
    if not allowed_extension(file.filename):
        flash("Only .doc and .docx files are accepted.", "danger")
        return redirect(url_for("convert.dashboard"))

    # ── Magic-byte check ─────────────────────────────────────────────
    if not validate_magic_bytes(file.stream):
        flash("File content does not match a valid Word document.", "danger")
        return redirect(url_for("convert.dashboard"))

    # ── Size check ───────────────────────────────────────────────────
    file.stream.seek(0, 2)          # seek to end
    file_size = file.stream.tell()
    file.stream.seek(0)
    max_bytes = current_app.config["MAX_UPLOAD_SIZE_MB"] * 1024 * 1024
    if file_size > max_bytes:
        flash(
            f"File exceeds the {current_app.config['MAX_UPLOAD_SIZE_MB']} MB limit.",
            "danger",
        )
        return redirect(url_for("convert.dashboard"))

    # ── Save upload with UUID prefix ─────────────────────────────────
    original_ext = file.filename.rsplit(".", 1)[1].lower()
    safe_stem = f"{uuid.uuid4().hex}"
    upload_filename = f"{safe_stem}.{original_ext}"
    upload_path = os.path.join(current_app.config["UPLOAD_FOLDER"], upload_filename)
    file.save(upload_path)

    # ── Log conversion record (pending) ──────────────────────────────
    record = Conversion(
        user_id=user.id,
        original_filename=file.filename,
        file_size_bytes=file_size,
        status="pending",
    )
    db.session.add(record)
    db.session.commit()

    # ── Run LibreOffice ───────────────────────────────────────────────
    converted_dir = current_app.config["CONVERTED_FOLDER"]
    try:
        pdf_path = convert_docx_to_pdf(upload_path, converted_dir)
        # Rename PDF to use the same UUID stem to avoid filename collisions
        final_pdf_name = f"{safe_stem}.pdf"
        final_pdf_path = os.path.join(converted_dir, final_pdf_name)
        if pdf_path != final_pdf_path:
            os.rename(pdf_path, final_pdf_path)

        record.converted_filename = final_pdf_name
        record.status = "success"
        record.completed_at = datetime.now(timezone.utc)
        db.session.commit()

        flash("Conversion successful! Your PDF is ready.", "success")
        return redirect(url_for("convert.history"))

    except Exception as exc:
        logger.exception("Conversion failed for record %s", record.id)
        record.status = "failed"
        record.error_message = str(exc)[:2000]   # truncate to column size
        record.completed_at = datetime.now(timezone.utc)
        db.session.commit()
        flash(f"Conversion failed: {exc}", "danger")
        return redirect(url_for("convert.dashboard"))

    finally:
        # Always clean up the uploaded source file after conversion attempt
        if os.path.exists(upload_path):
            try:
                os.remove(upload_path)
            except OSError:
                pass


# --------------------------------------------------------------------------- #
# Conversion history
# --------------------------------------------------------------------------- #
@convert_bp.route("/history")
@jwt_required()
def history():
    user = _get_current_user()
    page = request.args.get("page", 1, type=int)
    per_page = 10

    pagination = (
        Conversion.query
        .filter_by(user_id=user.id)
        .order_by(Conversion.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )
    return render_template(
        "history.html",
        user=user,
        conversions=pagination.items,
        pagination=pagination,
    )


# --------------------------------------------------------------------------- #
# Download PDF — ownership enforced
# --------------------------------------------------------------------------- #
@convert_bp.route("/download/<int:conversion_id>")
@jwt_required()
def download(conversion_id: int):
    user = _get_current_user()
    record = db.session.get(Conversion, conversion_id)

    if not record:
        abort(404)

    # Only the owner (or an admin) may download
    if record.user_id != user.id and not user.is_admin():
        abort(403)

    if record.status != "success" or not record.converted_filename:
        flash("This file is not available for download.", "warning")
        return redirect(url_for("convert.history"))

    pdf_path = os.path.join(
        current_app.config["CONVERTED_FOLDER"], record.converted_filename
    )
    if not os.path.exists(pdf_path):
        flash("Converted file not found. It may have been cleaned up.", "warning")
        return redirect(url_for("convert.history"))

    # Derive a human-readable download name from the original filename
    download_name = os.path.splitext(record.original_filename)[0] + ".pdf"

    return send_file(
        pdf_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )
