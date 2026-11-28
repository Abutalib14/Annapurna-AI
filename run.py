# This is the main file we run to start the application
# Run it with: python run.py
from app import create_app, db
from app.models import User

app = create_app()

if __name__ == '__main__':
    with app.app_context():
        # Create all database tables if they don't exist yet
        db.create_all()

        # If database is empty, load demo data so the app works right away
        if User.query.count() == 0:
            from app.seed import seed_demo_data
            seed_demo_data()
            print('Demo data loaded!')
            print('Login with: admin@annapurna.ai / admin123')

    # Start the development server
    app.run(debug=True, host='0.0.0.0', port=5233)
