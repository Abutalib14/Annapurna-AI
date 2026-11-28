from flask import Blueprint

waste = Blueprint('waste', __name__)

from app.waste import routes  # noqa: E402, F401
