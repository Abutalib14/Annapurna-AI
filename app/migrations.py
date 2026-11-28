from sqlalchemy import inspect, text

from app import db


def upgrade_schema():
    """Apply additive SQLite upgrades that create_all cannot perform."""
    inspector = inspect(db.engine)
    if not inspector.has_table('surplus_batch'):
        return

    column_names = {column['name'] for column in inspector.get_columns('surplus_batch')}
    if 'food_safety_confirmed' not in column_names:
        db.session.execute(text(
            'ALTER TABLE surplus_batch '
            'ADD COLUMN food_safety_confirmed BOOLEAN NOT NULL DEFAULT 0'
        ))
        db.session.commit()
