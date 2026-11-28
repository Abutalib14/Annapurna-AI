import os
from flask import Flask, abort, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from config import Config

# db handles all database operations
db = SQLAlchemy()

# login_manager handles user sessions (who is logged in)
login_manager = LoginManager()

# If user visits a page without logging in, send them to the login page
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in first.'
login_manager.login_message_category = 'warning'


def create_app():
    # Locate project root directory where templates and static folders live
    base_dir = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
    template_dir = os.path.join(base_dir, 'templates')
    static_dir = os.path.join(base_dir, 'static')

    # Create the Flask application with explicit template and static paths
    app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
    app.config.from_object(Config)

    # Connect the database and login manager to our app
    db.init_app(app)
    login_manager.init_app(app)

    # Register each section of the app as a blueprint
    # Blueprints keep related routes grouped together
    from app.auth import auth
    app.register_blueprint(auth, url_prefix='/auth')

    from app.main import main
    app.register_blueprint(main)

    from app.inventory import inventory
    app.register_blueprint(inventory, url_prefix='/inventory')

    from app.sales import sales
    app.register_blueprint(sales, url_prefix='/sales')

    from app.ai import ai
    app.register_blueprint(ai, url_prefix='/ai')

    from app.suppliers import suppliers
    app.register_blueprint(suppliers, url_prefix='/suppliers')

    from app.waste import waste
    app.register_blueprint(waste, url_prefix='/waste')

    from app.meals import meals
    app.register_blueprint(meals)

    from app.feedback import feedback
    app.register_blueprint(feedback)

    @app.before_request
    def limit_volunteer_access():
        if not current_user.is_authenticated or current_user.role != 'volunteer':
            return

        allowed_endpoints = {
            'auth.login',
            'auth.register',
            'auth.logout',
            'main.index',
            'main.home',
            'meals.volunteer_hub',
            'meals.donations',
            'meals.accept_donation',
            'feedback.submit_feedback',
            'feedback.food_safety',
            'static',
        }
        if request.endpoint not in allowed_endpoints:
            abort(403)

    @app.before_request
    def refresh_meal_pickup_deadlines():
        from app.meals.services import refresh_batch_statuses
        refresh_batch_statuses()

    # Register error pages (404, 500)
    from app.errors import errors
    app.register_blueprint(errors)

    return app
