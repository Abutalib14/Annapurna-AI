from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, FloatField, SelectField, TextAreaField, DateField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Optional, NumberRange

USER_ROLE_CHOICES = [
    ('staff', 'Kitchen Staff'),
    ('manager', 'Kitchen Manager'),
    ('admin', 'Administrator'),
    ('ngo', 'NGO'),
    ('volunteer', 'Volunteer'),
]

REGISTRATION_ROLE_CHOICES = [
    ('staff', 'Kitchen Staff'),
    ('ngo', 'NGO'),
    ('volunteer', 'Volunteer'),
]

# Form for the login page
class LoginForm(FlaskForm):
    role = SelectField('User Type', choices=[('', 'Any Role (Auto-detect)')] + USER_ROLE_CHOICES, default='')
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')
    submit = SubmitField('Login')

# Form for creating a new user account
class RegistrationForm(FlaskForm):
    role = SelectField('User Type', choices=REGISTRATION_ROLE_CHOICES, default='staff', validators=[DataRequired()])
    username = StringField('Username', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password', message='Passwords must match')])
    submit = SubmitField('Create Account')

# Form for adding or editing a food item in the master list
class FoodItemForm(FlaskForm):
    name = StringField('Food Name', validators=[DataRequired()])
    category = SelectField('Category', choices=[
        ('Grains', 'Grains'),
        ('Vegetables', 'Vegetables'),
        ('Protein', 'Protein'),
        ('Dairy', 'Dairy'),
        ('Oil', 'Oil'),
        ('Spices', 'Spices'),
        ('Legumes', 'Legumes'),
        ('Sweeteners', 'Sweeteners'),
        ('Condiments', 'Condiments'),
        ('Other', 'Other')
    ])
    unit = StringField('Unit (kg, litre, pieces)', validators=[DataRequired()])
    unit_price = FloatField('Unit Price (Rs)', validators=[DataRequired(), NumberRange(min=0)])
    minimum_stock = FloatField('Minimum Stock Level', validators=[Optional(), NumberRange(min=0)])
    description = TextAreaField('Description', validators=[Optional()])
    submit = SubmitField('Save Food Item')

# Form for adding or editing an inventory record
class InventoryForm(FlaskForm):
    food_item_id = SelectField('Food Item', coerce=int, validators=[DataRequired()])
    quantity = FloatField('Quantity', validators=[DataRequired(), NumberRange(min=0)])
    batch_number = StringField('Batch Number', validators=[Optional()])
    expiry_date = DateField('Expiry Date', validators=[Optional()], format='%Y-%m-%d')
    location = StringField('Storage Location', validators=[Optional()])
    submit = SubmitField('Save Inventory')

# Form for recording a sale
class SaleForm(FlaskForm):
    food_item_id = SelectField('Food Item', coerce=int, validators=[DataRequired()])
    quantity = FloatField('Quantity Sold', validators=[DataRequired(), NumberRange(min=0.01)])
    unit_price = FloatField('Unit Price (Rs)', validators=[DataRequired(), NumberRange(min=0)])
    notes = TextAreaField('Notes', validators=[Optional()])
    submit = SubmitField('Record Sale')

# Form for adding a supplier
class SupplierForm(FlaskForm):
    name = StringField('Supplier Name', validators=[DataRequired()])
    contact_person = StringField('Contact Person', validators=[Optional()])
    email = StringField('Email', validators=[Optional(), Email()])
    phone = StringField('Phone Number', validators=[Optional()])
    address = TextAreaField('Address', validators=[Optional()])
    submit = SubmitField('Save Supplier')

# Form for logging food waste
class WasteForm(FlaskForm):
    food_item_id = SelectField('Food Item', coerce=int, validators=[DataRequired()])
    quantity = FloatField('Quantity Wasted', validators=[DataRequired(), NumberRange(min=0.01)])
    reason = SelectField('Reason', choices=[
        ('Expired', 'Expired'),
        ('Spoiled', 'Spoiled'),
        ('Overcooked', 'Overcooked'),
        ('Damaged', 'Damaged'),
        ('Other', 'Other')
    ])
    notes = TextAreaField('Notes', validators=[Optional()])
    submit = SubmitField('Log Waste')
