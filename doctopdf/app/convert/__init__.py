from flask import Blueprint

convert_bp = Blueprint("convert", __name__)

from . import routes  # noqa: E402, F401
