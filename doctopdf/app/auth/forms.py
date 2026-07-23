"""
Manual validation helpers for auth forms.
We use plain dicts / request.form rather than WTForms to keep things lean,
but the validation logic is centralised here.
"""
import re
from typing import Optional

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
MIN_PASSWORD_LEN = 8


def validate_register(email: str, password: str, full_name: str) -> Optional[str]:
    """
    Returns an error string if validation fails, otherwise None.
    """
    if not email or not EMAIL_RE.match(email.strip()):
        return "A valid email address is required."
    if not full_name or len(full_name.strip()) < 2:
        return "Full name must be at least 2 characters."
    if not password or len(password) < MIN_PASSWORD_LEN:
        return f"Password must be at least {MIN_PASSWORD_LEN} characters."
    return None


def validate_login(email: str, password: str) -> Optional[str]:
    if not email:
        return "Email is required."
    if not password:
        return "Password is required."
    return None
