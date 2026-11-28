from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

# This function tells Flask-Login how to load a user from the database
# Flask-Login calls this automatically when checking if someone is logged in
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

# User model - stores login information for kitchen teams, administrators, and NGOs
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    # Role is selected from the account types offered during registration.
    role = db.Column(db.String(20), default='staff')
    created_at = db.Column(db.DateTime, default=utc_now)

    def set_password(self, password):
        # Store a hashed version of the password - never store plain text
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        # Check if the entered password matches the stored hash
        return check_password_hash(self.password_hash, password)

# FoodItem - the master list of all food products we manage
class FoodItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    unit = db.Column(db.String(20), nullable=False)  # e.g. 'kg', 'litre', 'pieces'
    unit_price = db.Column(db.Float, nullable=False)
    minimum_stock = db.Column(db.Float, default=0)  # alert when stock falls below this
    description = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=utc_now)

    def __repr__(self):
        return f'{self.name} ({self.unit})'

# Inventory - tracks how much of each food item we currently have
class Inventory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    food_item_id = db.Column(db.Integer, db.ForeignKey('food_item.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    batch_number = db.Column(db.String(50), default='')
    expiry_date = db.Column(db.DateTime, nullable=True)
    location = db.Column(db.String(100), default='Main Warehouse')
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    # Link to the FoodItem table so we can get food details from an inventory record
    food_item = db.relationship('FoodItem', backref='inventory_records')

# Sale - records every time we sell a food item
class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    food_item_id = db.Column(db.Integer, db.ForeignKey('food_item.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    total_price = db.Column(db.Float, nullable=False)  # quantity * unit_price
    sale_date = db.Column(db.DateTime, default=utc_now)
    notes = db.Column(db.Text, default='')
    food_item = db.relationship('FoodItem', backref='sales')

# Supplier - contact info for people we buy food items from
class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    contact_person = db.Column(db.String(100), default='')
    email = db.Column(db.String(120), default='')
    phone = db.Column(db.String(20), default='')
    address = db.Column(db.Text, default='')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utc_now)

# Waste - records food that was thrown away and why
class Waste(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    food_item_id = db.Column(db.Integer, db.ForeignKey('food_item.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(50), nullable=False)  # Expired, Spoiled, Damaged, etc.
    waste_date = db.Column(db.DateTime, default=utc_now)
    notes = db.Column(db.Text, default='')
    food_item = db.relationship('FoodItem', backref='waste_records')


class MealPlan(db.Model):
    __tablename__ = 'meal_plan'
    __table_args__ = (
        db.UniqueConstraint('meal_date', 'meal_slot', name='uq_meal_plan_date_slot'),
        db.CheckConstraint('expected_headcount > 0', name='ck_meal_plan_headcount_positive'),
        db.CheckConstraint("meal_slot IN ('breakfast', 'lunch', 'dinner')", name='ck_meal_plan_slot'),
        db.CheckConstraint("day_type IN ('normal', 'exam', 'holiday')", name='ck_meal_plan_day_type'),
        db.CheckConstraint('buffer_percent >= 0', name='ck_meal_plan_buffer_nonnegative'),
        db.CheckConstraint('actual_prepared_qty IS NULL OR actual_prepared_qty >= 0', name='ck_meal_plan_prepared_nonnegative'),
        db.CheckConstraint('actual_attendance IS NULL OR actual_attendance >= 0', name='ck_meal_plan_attendance_nonnegative'),
        db.CheckConstraint('actual_meals_consumed IS NULL OR actual_meals_consumed >= 0', name='ck_meal_plan_consumed_nonnegative'),
        db.CheckConstraint('remaining_meals IS NULL OR remaining_meals >= 0', name='ck_meal_plan_remaining_nonnegative'),
        db.CheckConstraint('actual_demand IS NULL OR actual_demand >= 0', name='ck_meal_plan_demand_nonnegative'),
        db.CheckConstraint('surplus_threshold_snapshot > 0', name='ck_meal_plan_threshold_positive'),
        db.CheckConstraint('pickup_window_snapshot > 0', name='ck_meal_plan_pickup_window_positive'),
        db.CheckConstraint('recommended_prep_qty >= 0', name='ck_meal_plan_recommended_nonnegative'),
        db.CheckConstraint('approved_prep_qty >= 0', name='ck_meal_plan_approved_nonnegative'),
        db.Index('ix_meal_plan_date_slot', 'meal_date', 'meal_slot'),
    )

    id = db.Column(db.Integer, primary_key=True)
    meal_date = db.Column(db.Date, nullable=False)
    meal_slot = db.Column(db.String(20), nullable=False)
    day_type = db.Column(db.String(20), nullable=False)
    expected_headcount = db.Column(db.Integer, nullable=False)
    buffer_percent = db.Column(db.Float, nullable=False)
    recommended_prep_qty = db.Column(db.Integer, nullable=False)
    approved_prep_qty = db.Column(db.Integer, nullable=False)
    actual_prepared_qty = db.Column(db.Integer)
    actual_attendance = db.Column(db.Integer)
    actual_meals_consumed = db.Column(db.Integer)
    remaining_meals = db.Column(db.Integer)
    actual_demand = db.Column(db.Integer)
    surplus_threshold_snapshot = db.Column(db.Integer, nullable=False)
    pickup_window_snapshot = db.Column(db.Integer, nullable=False)
    backup_alert_snapshot = db.Column(db.Integer, nullable=False)
    historical_min_sample_snapshot = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.Text, default='')
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    approved_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    consumption_recorded_at = db.Column(db.DateTime)

    created_by = db.relationship('User', foreign_keys=[created_by_id])
    approved_by = db.relationship('User', foreign_keys=[approved_by_id])
    surplus_batch = db.relationship('SurplusBatch', back_populates='meal_plan', uselist=False)

    @property
    def shortage(self):
        if self.actual_demand is None:
            return 0
        return max(0, self.actual_demand - self.approved_prep_qty)

    @property
    def surplus(self):
        return self.remaining_meals or 0


class SurplusBatch(db.Model):
    __tablename__ = 'surplus_batch'
    __table_args__ = (
        db.UniqueConstraint('meal_plan_id', name='uq_surplus_batch_meal_plan'),
        db.CheckConstraint('quantity > 0', name='ck_surplus_batch_quantity_positive'),
        db.CheckConstraint("status IN ('pending', 'accepted', 'backup_alert', 'expired', 'picked_up')", name='ck_surplus_batch_status'),
        db.CheckConstraint('food_safety_confirmed = 1', name='ck_surplus_batch_safety_confirmed'),
        db.CheckConstraint('pickup_window_minutes > 0', name='ck_surplus_batch_window_positive'),
        db.Index('ix_surplus_batch_status_deadline', 'status', 'pickup_deadline'),
    )

    id = db.Column(db.Integer, primary_key=True)
    meal_plan_id = db.Column(db.Integer, db.ForeignKey('meal_plan.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    food_category = db.Column(db.String(80), nullable=False)
    prepared_at = db.Column(db.DateTime, nullable=False)
    food_safety_notes = db.Column(db.Text, default='')
    storage_condition = db.Column(db.String(120), nullable=False)
    food_safety_confirmed = db.Column(db.Boolean, nullable=False, default=False)
    pickup_window_minutes = db.Column(db.Integer, nullable=False)
    backup_alert_minutes = db.Column(db.Integer, nullable=False)
    pickup_deadline = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending')
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    accepted_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    picked_up_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    accepted_at = db.Column(db.DateTime)
    picked_up_at = db.Column(db.DateTime)

    meal_plan = db.relationship('MealPlan', back_populates='surplus_batch')
    created_by = db.relationship('User', foreign_keys=[created_by_id])
    accepted_by = db.relationship('User', foreign_keys=[accepted_by_id])
    picked_up_by = db.relationship('User', foreign_keys=[picked_up_by_id])
    waste_outcomes = db.relationship('MealWasteOutcome', back_populates='surplus_batch')


class MealWasteOutcome(db.Model):
    __tablename__ = 'meal_waste_outcome'
    __table_args__ = (
        db.CheckConstraint('quantity > 0', name='ck_meal_waste_quantity_positive'),
        db.CheckConstraint(
            "outcome IN ('expired', 'composted', 'internal_consumption', 'rejected_safety')",
            name='ck_meal_waste_outcome',
        ),
        db.CheckConstraint(
            "reason IN ('low_turnout', 'exam_day', 'holiday', 'late_ngo_pickup', 'weather', 'overproduction', 'food_safety_failure', 'other')",
            name='ck_meal_waste_reason',
        ),
        db.Index('ix_meal_waste_meal_created', 'meal_plan_id', 'created_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    meal_plan_id = db.Column(db.Integer, db.ForeignKey('meal_plan.id'), nullable=False)
    surplus_batch_id = db.Column(db.Integer, db.ForeignKey('surplus_batch.id'))
    quantity = db.Column(db.Integer, nullable=False)
    outcome = db.Column(db.String(30), nullable=False)
    reason = db.Column(db.String(40), nullable=False)
    notes = db.Column(db.Text, default='')
    actor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    meal_plan = db.relationship('MealPlan', backref='waste_outcomes')
    surplus_batch = db.relationship('SurplusBatch', back_populates='waste_outcomes')
    actor = db.relationship('User')


class SystemSettings(db.Model):
    __tablename__ = 'system_settings'
    __table_args__ = (
        db.CheckConstraint('default_buffer_percent >= 0', name='ck_settings_default_buffer'),
        db.CheckConstraint('maximum_buffer_percent >= 0', name='ck_settings_maximum_buffer'),
        db.CheckConstraint('surplus_threshold > 0', name='ck_settings_surplus_threshold'),
        db.CheckConstraint('pickup_window_minutes > 0', name='ck_settings_pickup_window'),
        db.CheckConstraint('backup_alert_minutes > 0', name='ck_settings_backup_alert'),
        db.CheckConstraint('historical_min_sample_size >= 3', name='ck_settings_sample_size'),
    )

    id = db.Column(db.Integer, primary_key=True)
    default_buffer_percent = db.Column(db.Float, nullable=False, default=5)
    surplus_threshold = db.Column(db.Integer, nullable=False, default=15)
    pickup_window_minutes = db.Column(db.Integer, nullable=False, default=90)
    backup_alert_minutes = db.Column(db.Integer, nullable=False, default=15)
    maximum_buffer_percent = db.Column(db.Float, nullable=False, default=50)
    historical_min_sample_size = db.Column(db.Integer, nullable=False, default=3)
    updated_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    updated_by = db.relationship('User')


class AuditLog(db.Model):
    __tablename__ = 'audit_log'
    __table_args__ = (
        db.Index('ix_audit_log_created_at', 'created_at'),
        db.Index('ix_audit_log_entity', 'entity_type', 'entity_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    action = db.Column(db.String(60), nullable=False)
    entity_type = db.Column(db.String(40), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)
    previous_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    reason = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    actor = db.relationship('User')


class UserFeedback(db.Model):
    __tablename__ = 'user_feedback'
    __table_args__ = (
        db.CheckConstraint(
            "kind IN ('feedback', 'complaint', 'review')",
            name='ck_user_feedback_kind',
        ),
        db.CheckConstraint(
            'rating IS NULL OR rating BETWEEN 1 AND 5',
            name='ck_user_feedback_rating',
        ),
        db.CheckConstraint(
            "status IN ('new', 'in_review', 'resolved')",
            name='ck_user_feedback_status',
        ),
        db.Index('ix_user_feedback_status_created', 'status', 'created_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    submitted_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    kind = db.Column(db.String(20), nullable=False)
    subject = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Integer)
    status = db.Column(db.String(20), nullable=False, default='new')
    staff_response = db.Column(db.Text, nullable=False, default='')
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    submitted_by = db.relationship('User')
