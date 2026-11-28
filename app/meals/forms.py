from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    DateTimeLocalField,
    FloatField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional


class MealPlanForm(FlaskForm):
    meal_date = DateField('Meal date', validators=[DataRequired()], format='%Y-%m-%d')
    meal_slot = SelectField(
        'Meal slot',
        choices=[('breakfast', 'Breakfast'), ('lunch', 'Lunch'), ('dinner', 'Dinner')],
        validators=[DataRequired()],
    )
    day_type = SelectField(
        'Day type',
        choices=[('normal', 'Normal day'), ('exam', 'Exam day'), ('holiday', 'Holiday / weekend')],
        validators=[DataRequired()],
    )
    expected_headcount = IntegerField(
        'Expected headcount',
        validators=[InputRequired(), NumberRange(min=1, max=100000)],
    )
    buffer_percent = FloatField(
        'Safety buffer (%)',
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    notes = TextAreaField('Notes', validators=[Optional(), Length(max=2000)])
    submit = SubmitField('Calculate meal plan')


class ConsumptionForm(FlaskForm):
    actual_prepared_qty = IntegerField(
        'Meals prepared',
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
    )
    actual_attendance = IntegerField(
        'Actual attendance',
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
    )
    actual_meals_consumed = IntegerField(
        'Meals consumed',
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
    )
    remaining_meals = IntegerField(
        'Meals remaining',
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
    )
    actual_demand = IntegerField(
        'Actual demand',
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
    )
    submit = SubmitField('Save consumption')


class OverrideForm(FlaskForm):
    approved_prep_qty = IntegerField(
        'Final approved preparation quantity',
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
    )
    reason = TextAreaField(
        'Reason for override',
        validators=[DataRequired(), Length(min=5, max=1000)],
    )
    submit = SubmitField('Approve override')


class SurplusBatchForm(FlaskForm):
    quantity = IntegerField(
        'Surplus meals for donation',
        validators=[InputRequired(), NumberRange(min=1, max=100000)],
    )
    food_category = StringField(
        'Food category',
        validators=[DataRequired(), Length(max=80)],
    )
    prepared_at = DateTimeLocalField(
        'Preparation time',
        validators=[DataRequired()],
        format='%Y-%m-%dT%H:%M',
    )
    storage_condition = StringField(
        'Storage / holding condition',
        validators=[DataRequired(), Length(max=120)],
    )
    food_safety_confirmed = BooleanField('I confirm this food passes our safety checks')
    food_safety_notes = TextAreaField('Food safety notes', validators=[Optional(), Length(max=2000)])
    submit = SubmitField('Create donation batch')


class MealWasteOutcomeForm(FlaskForm):
    quantity = IntegerField(
        'Quantity',
        validators=[InputRequired(), NumberRange(min=1, max=100000)],
    )
    outcome = SelectField(
        'Outcome',
        choices=[
            ('expired', 'Expired'),
            ('composted', 'Composted'),
            ('internal_consumption', 'Internal consumption'),
            ('rejected_safety', 'Rejected for safety reasons'),
        ],
        validators=[DataRequired()],
    )
    reason = SelectField(
        'Reason',
        choices=[
            ('low_turnout', 'Low turnout'),
            ('exam_day', 'Exam day'),
            ('holiday', 'Holiday'),
            ('late_ngo_pickup', 'Late NGO pickup'),
            ('weather', 'Weather conditions'),
            ('overproduction', 'Overproduction'),
            ('food_safety_failure', 'Food safety failure'),
            ('other', 'Other'),
        ],
        validators=[DataRequired()],
    )
    notes = TextAreaField('Notes', validators=[Optional(), Length(max=2000)])
    submit = SubmitField('Record outcome')


class SystemSettingsForm(FlaskForm):
    default_buffer_percent = FloatField(
        'Default buffer (%)',
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    surplus_threshold = IntegerField(
        'Surplus donation threshold (meals)',
        validators=[InputRequired(), NumberRange(min=1, max=100000)],
    )
    pickup_window_minutes = IntegerField(
        'Pickup window (minutes)',
        validators=[InputRequired(), NumberRange(min=1, max=1440)],
    )
    backup_alert_minutes = IntegerField(
        'Backup alert before pickup deadline (minutes)',
        validators=[InputRequired(), NumberRange(min=1, max=1440)],
    )
    maximum_buffer_percent = FloatField(
        'Maximum permitted buffer (%)',
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    historical_min_sample_size = IntegerField(
        'Historical minimum sample size',
        validators=[InputRequired(), NumberRange(min=3, max=1000)],
    )
    submit = SubmitField('Save settings')


class ActionForm(FlaskForm):
    submit = SubmitField('Confirm')


class UserRoleForm(FlaskForm):
    role = SelectField(
        'Access role',
        choices=[
            ('staff', 'Kitchen staff'),
            ('manager', 'Mess manager'),
            ('ngo', 'NGO account'),
            ('volunteer', 'Volunteer'),
        ],
        validators=[DataRequired()],
    )
    reason = StringField('Reason', validators=[DataRequired(), Length(min=5, max=300)])
    submit = SubmitField('Save role')
