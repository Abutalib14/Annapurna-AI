from flask import Blueprint

meals = Blueprint('meals', __name__)

from app.meals import routes  # noqa: E402, F401
