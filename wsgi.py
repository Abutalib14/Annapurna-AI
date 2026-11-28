# Entry point for production servers (Render / gunicorn).
# Creates the database tables and demo data on first start,
# the same way run.py does for local development.
from app import create_app, db
from app.models import User

app = create_app()

with app.app_context():
    db.create_all()
    if User.query.count() == 0:
        from app.seed import seed_demo_data

        seed_demo_data()
        print("Demo data loaded!")
