from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.auth import auth
from app.models import User
from app.forms import LoginForm, RegistrationForm
from app import db


ALLOWED_ROLES = {'staff', 'manager', 'admin', 'ngo', 'volunteer'}
PUBLIC_REGISTRATION_ROLES = {'staff', 'ngo', 'volunteer'}


@auth.route('/login', methods=['GET', 'POST'])
def login():
    # If user is already logged in, send them to dashboard
    if current_user.is_authenticated:
        destination = 'meals.volunteer_hub' if current_user.role == 'volunteer' else 'main.dashboard'
        return redirect(url_for(destination))

    selected_role = request.args.get('role', '').lower()
    form = LoginForm()
    if request.method == 'GET' and selected_role in ALLOWED_ROLES:
        form.role.data = selected_role

    if form.validate_on_submit():
        # Find user by email in the database
        user = User.query.filter_by(email=form.email.data).first()

        if user and user.check_password(form.password.data):
            # Login successful - remember user session
            login_user(user, remember=form.remember_me.data)
            flash(f'Welcome back, {user.username} ({user.role.capitalize()})!', 'success')
            destination = 'meals.volunteer_hub' if user.role == 'volunteer' else 'main.dashboard'
            return redirect(url_for(destination))
        else:
            flash('Wrong email or password. Please try again.', 'danger')

    return render_template('auth/login.html', form=form, selected_role=selected_role)


@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.index'))


@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        destination = 'meals.volunteer_hub' if current_user.role == 'volunteer' else 'main.dashboard'
        return redirect(url_for(destination))

    selected_role = request.args.get('role', 'staff').lower()
    if selected_role not in PUBLIC_REGISTRATION_ROLES:
        selected_role = 'staff'
    form = RegistrationForm()
    if request.method == 'GET':
        form.role.data = selected_role

    if form.validate_on_submit():
        # Check if the email or username is already used by someone else
        existing_email = User.query.filter_by(email=form.email.data).first()
        if existing_email:
            flash('That email is already registered.', 'danger')
            return render_template('auth/register.html', form=form, selected_role=selected_role)

        existing_username = User.query.filter_by(username=form.username.data).first()
        if existing_username:
            flash('That username is already taken. Please choose another.', 'danger')
            return render_template('auth/register.html', form=form, selected_role=selected_role)

        if form.role.data not in PUBLIC_REGISTRATION_ROLES:
            flash('That account type cannot be assigned during public registration.', 'danger')
            return render_template('auth/register.html', form=form, selected_role='staff')
        chosen_role = form.role.data

        # Create new user with selected role and save to database
        new_user = User(username=form.username.data, email=form.email.data, role=chosen_role)
        new_user.set_password(form.password.data)
        db.session.add(new_user)
        db.session.commit()

        flash(f'Account created as {chosen_role.capitalize()}! You can now log in.', 'success')
        return redirect(url_for('auth.login', role=chosen_role))

    return render_template('auth/register.html', form=form, selected_role=selected_role)
