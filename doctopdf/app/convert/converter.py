"""
LibreOffice headless conversion wrapper.

Converts a .doc / .docx file to PDF using:
    soffice --headless --norestore --convert-to pdf --outdir <dir> <file>

Raises RuntimeError on failure.
Returns the absolute path to the generated PDF on success.

Scaling note: LibreOffice is not safe to run concurrently from the same
user profile directory. For a single-instance deployment this synchronous,
per-request call is acceptable. For scale-out, use a task queue (Celery/RQ)
with one worker per LibreOffice instance, or pass --env "UserInstallation=..."
to give each call an isolated profile directory.
"""

import os
import subprocess
import tempfile
import shutil
import logging

logger = logging.getLogger(__name__)


def convert_docx_to_pdf(input_path: str, output_dir: str) -> str:
    """
    Convert a .doc/.docx file to PDF.

    Parameters
    ----------
    input_path : str
        Absolute path to the source Word document.
    output_dir : str
        Directory where LibreOffice will write the PDF.

    Returns
    -------
    str
        Absolute path to the generated PDF file.

    Raises
    ------
    RuntimeError
        If LibreOffice returns a non-zero exit code or the output file is
        not found after a successful run.
    FileNotFoundError
        If the `soffice` binary is not on PATH.
    """
    # Give each conversion an isolated LibreOffice user profile so concurrent
    # calls don't corrupt each other's lock files.
    tmp_profile = tempfile.mkdtemp(prefix="lo_profile_")
    try:
        result = subprocess.run(
            [
                "soffice",
                f"-env:UserInstallation=file://{tmp_profile}",
                "--headless",
                "--norestore",
                "--convert-to", "pdf",
                "--outdir", output_dir,
                input_path,
            ],
            capture_output=True,
            timeout=60,
        )
    finally:
        shutil.rmtree(tmp_profile, ignore_errors=True)

    if result.returncode != 0:
        stderr = result.stderr.decode(errors="replace")
        logger.error("LibreOffice conversion failed: %s", stderr)
        raise RuntimeError(f"LibreOffice error: {stderr}")

    expected_name = os.path.splitext(os.path.basename(input_path))[0] + ".pdf"
    output_path = os.path.join(output_dir, expected_name)

    if not os.path.exists(output_path):
        stdout = result.stdout.decode(errors="replace")
        raise RuntimeError(
            f"Conversion reported success but output file not found. stdout={stdout}"
        )

    return output_path


# ------------------------------------------------------------------ #
# File validation helpers
# ------------------------------------------------------------------ #

# Magic bytes for OOXML (.docx) and legacy OLE (.doc / .xls / etc.)
_MAGIC_OOXML = b"PK\x03\x04"          # ZIP-based; docx is a zip archive
_MAGIC_OLE   = b"\xd0\xcf\x11\xe0"    # Compound Document (legacy .doc)

ALLOWED_EXTENSIONS = {"doc", "docx"}
ALLOWED_MIMETYPES  = {
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-word",
}


def allowed_extension(filename: str) -> bool:
    """Return True if the filename has an allowed extension."""
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def validate_magic_bytes(file_stream) -> bool:
    """
    Read the first 4 bytes of the stream to verify the file is actually a
    Word document (OOXML .docx or legacy OLE .doc).  Resets the stream
    position to 0 before returning.
    """
    header = file_stream.read(4)
    file_stream.seek(0)
    return header.startswith(_MAGIC_OOXML) or header.startswith(_MAGIC_OLE)
