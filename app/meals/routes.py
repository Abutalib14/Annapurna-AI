from datetime import date, timedelta

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import db
from app.auth.permissions import roles_required
from app.meals import meals
from app.meals.forms import (
    ActionForm,
    ConsumptionForm,
    MealPlanForm,
    MealWasteOutcomeForm,
    OverrideForm,
    SurplusBatchForm,
    SystemSettingsForm,
    UserRoleForm,
)
from app.meals.services import (
    DEFAULT_SETTINGS,
    add_audit_log,
    available_surplus_for_plan,
    build_historical_insights,
    calculate_recommended_prep_qty,
    get_settings,
)
from app.models import AuditLog, MealPlan, MealWasteOutcome, SurplusBatch, SystemSettings, User, utc_now


def donation_batch_rows(batches, now):
    return [
        {
            'batch': batch,
            'minutes_remaining': max(0, int((batch.pickup_deadline - now).total_seconds() // 60)),
        }
        for batch in batches
    ]


@meals.route('/meals')
@login_required
def index():
    plans = MealPlan.query.order_by(MealPlan.meal_date.desc(), MealPlan.meal_slot).all()
    return render_template('meals/index.html', plans=plans)


@meals.route('/meals/plans/new', methods=['GET', 'POST'])
@login_required
@roles_required('staff', 'manager', 'admin')
def create_plan():
    settings = get_settings()
    form = MealPlanForm()
    if request.method == 'GET':
        form.meal_date.data = date.today()
        form.meal_slot.data = 'lunch'
        form.day_type.data = 'normal'
        form.buffer_percent.data = settings['default_buffer_percent']

    if form.validate_on_submit():
        if form.buffer_percent.data > settings['maximum_buffer_percent']:
            form.buffer_percent.errors.append(
                'Buffer cannot exceed the configured maximum of {}%.'.format(
                    settings['maximum_buffer_percent']
                )
            )
        elif MealPlan.query.filter_by(
            meal_date=form.meal_date.data,
            meal_slot=form.meal_slot.data,
        ).first():
            flash('A plan already exists for this meal slot and date.', 'warning')
            return render_template(
                'meals/plan_form.html',
                form=form,
                settings=settings,
                insights=[],
            )
        else:
            recommendation = calculate_recommended_prep_qty(
                form.expected_headcount.data,
                form.buffer_percent.data,
                settings['maximum_buffer_percent'],
            )
            insights = build_historical_insights(
                form.meal_slot.data,
                form.day_type.data,
                form.expected_headcount.data,
                settings['historical_min_sample_size'],
            )
            if not request.form.get('confirm_plan'):
                return render_template(
                    'meals/plan_preview.html',
                    form=form,
                    recommendation=recommendation,
                    insights=insights,
                )

            plan = MealPlan(
                meal_date=form.meal_date.data,
                meal_slot=form.meal_slot.data,
                day_type=form.day_type.data,
                expected_headcount=form.expected_headcount.data,
                buffer_percent=form.buffer_percent.data,
                recommended_prep_qty=recommendation,
                approved_prep_qty=recommendation,
                surplus_threshold_snapshot=settings['surplus_threshold'],
                pickup_window_snapshot=settings['pickup_window_minutes'],
                backup_alert_snapshot=settings['backup_alert_minutes'],
                historical_min_sample_snapshot=settings['historical_min_sample_size'],
                notes=form.notes.data or '',
                created_by_id=current_user.id,
            )
            db.session.add(plan)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                if MealPlan.query.filter_by(
                    meal_date=form.meal_date.data,
                    meal_slot=form.meal_slot.data,
                ).first():
                    flash('A plan already exists for this meal slot and date.', 'warning')
                    return render_template(
                        'meals/plan_form.html',
                        form=form,
                        settings=settings,
                        insights=[],
                    )
                raise

            flash('Meal plan created: {} meals recommended.'.format(recommendation), 'success')
            return render_template(
                'meals/plan_created.html',
                plan=plan,
                insights=insights,
            )

    insights = []
    if form.meal_slot.data and form.day_type.data and form.expected_headcount.data:
        insights = build_historical_insights(
            form.meal_slot.data,
            form.day_type.data,
            form.expected_headcount.data,
            settings['historical_min_sample_size'],
        )
    return render_template(
        'meals/plan_form.html',
        form=form,
        settings=settings,
        insights=insights,
    )


@meals.route('/meals/plans/<int:plan_id>')
@login_required
def plan_detail(plan_id):
    plan = db.get_or_404(MealPlan, plan_id)
    batch_form = SurplusBatchForm()
    if batch_form.prepared_at.data is None:
        batch_form.prepared_at.data = utc_now()
    return render_template(
        'meals/plan_detail.html',
        plan=plan,
        available_surplus=available_surplus_for_plan(plan),
        action_form=ActionForm(),
        override_form=OverrideForm(),
        batch_form=batch_form,
    )


@meals.route('/meals/plans/<int:plan_id>/consumption', methods=['GET', 'POST'])
@login_required
@roles_required('staff', 'manager', 'admin')
def record_consumption(plan_id):
    plan = db.get_or_404(MealPlan, plan_id)
    form = ConsumptionForm()
    if plan.consumption_recorded_at:
        flash('Consumption has already been recorded for this meal.', 'warning')
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))

    if form.validate_on_submit():
        if form.actual_meals_consumed.data + form.remaining_meals.data != form.actual_prepared_qty.data:
            form.remaining_meals.errors.append(
                'Meals consumed plus meals remaining must equal the number prepared.'
            )
        else:
            plan.actual_prepared_qty = form.actual_prepared_qty.data
            plan.actual_attendance = form.actual_attendance.data
            plan.actual_meals_consumed = form.actual_meals_consumed.data
            plan.remaining_meals = form.remaining_meals.data
            plan.actual_demand = form.actual_demand.data
            plan.consumption_recorded_at = utc_now()
            add_audit_log(
                actor_id=current_user.id,
                action='consumption_recorded',
                entity_type='meal_plan',
                entity_id=plan.id,
                new_value={
                    'prepared': plan.actual_prepared_qty,
                    'attendance': plan.actual_attendance,
                    'consumed': plan.actual_meals_consumed,
                    'remaining': plan.remaining_meals,
                    'demand': plan.actual_demand,
                },
            )
            db.session.commit()
            flash('Actual meal consumption saved.', 'success')
            return redirect(url_for('meals.plan_detail', plan_id=plan.id))
    return render_template('meals/consumption_form.html', form=form, plan=plan)


@meals.route('/meals/plans/<int:plan_id>/override', methods=['POST'])
@login_required
@roles_required('manager', 'admin')
def override_plan(plan_id):
    plan = db.get_or_404(MealPlan, plan_id)
    form = OverrideForm()
    if plan.consumption_recorded_at:
        flash('Preparation cannot be overridden after consumption is recorded.', 'danger')
    elif form.validate_on_submit():
        previous_quantity = plan.approved_prep_qty
        plan.approved_prep_qty = form.approved_prep_qty.data
        plan.approved_by_id = current_user.id
        add_audit_log(
            actor_id=current_user.id,
            action='preparation_overridden',
            entity_type='meal_plan',
            entity_id=plan.id,
            previous_value={
                'recommended_quantity': plan.recommended_prep_qty,
                'approved_quantity': previous_quantity,
            },
            new_value={'approved_quantity': plan.approved_prep_qty},
            reason=form.reason.data.strip(),
        )
        db.session.commit()
        flash('Approved quantity updated and recorded in the audit history.', 'success')
    else:
        flash('Override was not saved. Enter a valid quantity and a reason.', 'danger')
    return redirect(url_for('meals.plan_detail', plan_id=plan.id))


@meals.route('/meals/plans/<int:plan_id>/surplus', methods=['POST'])
@login_required
@roles_required('staff', 'manager', 'admin')
def create_surplus_batch(plan_id):
    plan = db.get_or_404(MealPlan, plan_id)
    form = SurplusBatchForm()
    if not form.validate_on_submit():
        flash('Donation batch was not created. Complete all required fields and confirm food safety.', 'danger')
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))
    if plan.consumption_recorded_at is None:
        flash('Record actual consumption before registering surplus.', 'warning')
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))
    if not form.food_safety_confirmed.data:
        flash('Food safety was not confirmed. This surplus cannot be offered for donation.', 'danger')
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))
    if form.prepared_at.data > utc_now():
        flash('Preparation time cannot be in the future.', 'danger')
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))
    if SurplusBatch.query.filter_by(meal_plan_id=plan.id).first():
        flash('A donation batch already exists for this meal.', 'warning')
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))
    if form.quantity.data < plan.surplus_threshold_snapshot:
        flash(
            'Surplus is below the saved donation threshold of {} meals. Record its actual outcome instead.'.format(
                plan.surplus_threshold_snapshot
            ),
            'warning',
        )
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))
    if form.quantity.data > available_surplus_for_plan(plan):
        flash('Donation quantity exceeds the unallocated remaining meals.', 'danger')
        return redirect(url_for('meals.plan_detail', plan_id=plan.id))

    created_at = utc_now()
    batch = SurplusBatch(
        meal_plan_id=plan.id,
        quantity=form.quantity.data,
        food_category=form.food_category.data.strip(),
        prepared_at=form.prepared_at.data,
        food_safety_notes=form.food_safety_notes.data or '',
        storage_condition=form.storage_condition.data.strip(),
        food_safety_confirmed=True,
        pickup_window_minutes=plan.pickup_window_snapshot,
        backup_alert_minutes=plan.backup_alert_snapshot,
        pickup_deadline=created_at + timedelta(minutes=plan.pickup_window_snapshot),
        status='pending',
        created_by_id=current_user.id,
        created_at=created_at,
    )
    db.session.add(batch)
    db.session.flush()
    add_audit_log(
        actor_id=current_user.id,
        action='donation_batch_created',
        entity_type='surplus_batch',
        entity_id=batch.id,
        new_value={'quantity': batch.quantity, 'status': batch.status},
        reason=batch.food_safety_notes,
    )
    db.session.commit()
    flash('Donation batch registered. Staff safety confirmation does not replace safe holding and pickup practices.', 'success')
    return redirect(url_for('meals.donations'))


@meals.route('/volunteer')
@login_required
@roles_required('volunteer')
def volunteer_hub():
    now = utc_now()
    available = SurplusBatch.query.filter(
        SurplusBatch.status.in_(('pending', 'backup_alert')),
        SurplusBatch.accepted_by_id.is_(None),
        SurplusBatch.food_safety_confirmed.is_(True),
        SurplusBatch.pickup_deadline > now,
    ).order_by(SurplusBatch.pickup_deadline.asc()).limit(50).all()
    active = SurplusBatch.query.filter(
        SurplusBatch.accepted_by_id == current_user.id,
        SurplusBatch.status.in_(('accepted', 'backup_alert')),
    ).order_by(SurplusBatch.pickup_deadline.asc()).limit(50).all()
    history = SurplusBatch.query.filter(
        SurplusBatch.accepted_by_id == current_user.id,
        SurplusBatch.status.in_(('picked_up', 'expired')),
    ).order_by(SurplusBatch.pickup_deadline.desc()).limit(25).all()

    return render_template(
        'meals/volunteer_hub.html',
        available_batches=donation_batch_rows(available, now),
        active_pickups=donation_batch_rows(active, now),
        pickup_history=history,
        action_form=ActionForm(),
    )


@meals.route('/donations')
@login_required
def donations():
    batches = SurplusBatch.query.order_by(SurplusBatch.pickup_deadline.asc()).all()
    now = utc_now()
    batch_rows = donation_batch_rows(batches, now)
    return render_template('meals/donations.html', batches=batch_rows, action_form=ActionForm())


@meals.route('/donations/<int:batch_id>/accept', methods=['POST'])
@login_required
@roles_required('ngo', 'volunteer')
def accept_donation(batch_id):
    batch = db.get_or_404(SurplusBatch, batch_id)
    form = ActionForm()
    now = utc_now()
    if not form.validate_on_submit():
        flash('Donation acceptance was not confirmed. Refresh the page and try again.', 'danger')
        return redirect(url_for('meals.donations'))

    updated = SurplusBatch.query.filter(
        SurplusBatch.id == batch.id,
        SurplusBatch.status.in_(('pending', 'backup_alert')),
        SurplusBatch.accepted_by_id.is_(None),
        SurplusBatch.food_safety_confirmed.is_(True),
        SurplusBatch.pickup_deadline > now,
    ).update(
        {
            SurplusBatch.status: 'accepted',
            SurplusBatch.accepted_by_id: current_user.id,
            SurplusBatch.accepted_at: now,
        },
        synchronize_session=False,
    )
    if updated != 1:
        db.session.rollback()
        flash('This batch is no longer available for acceptance.', 'danger')
        return redirect(url_for('meals.donations'))
    add_audit_log(
        actor_id=current_user.id,
        action='donation_accepted',
        entity_type='surplus_batch',
        entity_id=batch.id,
        new_value={
            'status': 'accepted',
            'accepted_by_user_id': current_user.id,
            'accepted_by_role': current_user.role,
        },
    )
    db.session.commit()
    flash('Donation accepted. Confirm pickup before the deadline.', 'success')
    return redirect(url_for('meals.donations'))


@meals.route('/donations/<int:batch_id>/pickup', methods=['POST'])
@login_required
@roles_required('staff', 'manager', 'admin')
def confirm_pickup(batch_id):
    batch = db.get_or_404(SurplusBatch, batch_id)
    form = ActionForm()
    now = utc_now()
    if not form.validate_on_submit():
        flash('Pickup confirmation was not submitted. Refresh the page and try again.', 'danger')
        return redirect(url_for('meals.donations'))

    updated = SurplusBatch.query.filter(
        SurplusBatch.id == batch.id,
        SurplusBatch.status.in_(('accepted', 'backup_alert')),
        SurplusBatch.accepted_by_id.isnot(None),
        SurplusBatch.pickup_deadline > now,
        SurplusBatch.picked_up_at.is_(None),
    ).update(
        {
            SurplusBatch.status: 'picked_up',
            SurplusBatch.picked_up_by_id: current_user.id,
            SurplusBatch.picked_up_at: now,
        },
        synchronize_session=False,
    )
    if updated != 1:
        db.session.rollback()
        flash('Pickup cannot be confirmed: the batch is not accepted, has expired, or was already collected.', 'danger')
        return redirect(url_for('meals.donations'))
    add_audit_log(
        actor_id=current_user.id,
        action='donation_picked_up',
        entity_type='surplus_batch',
        entity_id=batch.id,
        new_value={'status': 'picked_up', 'quantity': batch.quantity},
    )
    db.session.commit()
    flash('Pickup confirmed and verified donation totals updated.', 'success')
    return redirect(url_for('meals.donations'))


@meals.route('/meals/plans/<int:plan_id>/outcomes', methods=['GET', 'POST'])
@login_required
@roles_required('staff', 'manager', 'admin')
def record_outcome(plan_id):
    plan = db.get_or_404(MealPlan, plan_id)
    batch_id = request.args.get('batch_id', type=int)
    batch = db.get_or_404(SurplusBatch, batch_id) if batch_id else None
    if batch and batch.meal_plan_id != plan.id:
        abort(404)

    form = MealWasteOutcomeForm()
    if form.validate_on_submit():
        if plan.consumption_recorded_at is None:
            flash('Record meal consumption before recording a surplus outcome.', 'warning')
        elif batch and batch.status == 'picked_up':
            flash('Picked-up donations cannot also be recorded as waste or compost.', 'danger')
        elif batch and batch.status != 'expired':
            flash('Only an expired, uncollected batch can be recorded as a waste outcome.', 'danger')
        elif form.outcome.data == 'rejected_safety' and form.reason.data != 'food_safety_failure':
            flash('A safety rejection must use the Food Safety Failure reason.', 'danger')
        else:
            if batch:
                already_recorded = db.session.query(
                    func.coalesce(func.sum(MealWasteOutcome.quantity), 0)
                ).filter_by(surplus_batch_id=batch.id).scalar()
                available_quantity = max(0, batch.quantity - already_recorded)
            else:
                available_quantity = available_surplus_for_plan(plan)

            if form.quantity.data > available_quantity:
                flash('Outcome quantity exceeds the unallocated surplus of {} meals.'.format(available_quantity), 'danger')
            else:
                outcome = MealWasteOutcome(
                    meal_plan_id=plan.id,
                    surplus_batch_id=batch.id if batch else None,
                    quantity=form.quantity.data,
                    outcome=form.outcome.data,
                    reason=form.reason.data,
                    notes=form.notes.data or '',
                    actor_id=current_user.id,
                )
                db.session.add(outcome)
                db.session.flush()
                add_audit_log(
                    actor_id=current_user.id,
                    action='meal_outcome_recorded',
                    entity_type='meal_waste_outcome',
                    entity_id=outcome.id,
                    new_value={'quantity': outcome.quantity, 'outcome': outcome.outcome},
                    reason=outcome.reason,
                )
                db.session.commit()
                flash('Meal surplus outcome recorded.', 'success')
                return redirect(url_for('meals.plan_detail', plan_id=plan.id))

    outcomes = MealWasteOutcome.query.order_by(MealWasteOutcome.created_at.desc()).limit(200).all()
    return render_template(
        'meals/outcome_form.html',
        form=form,
        plan=plan,
        batch=batch,
        outcomes=outcomes,
    )


@meals.route('/meals/outcomes')
@login_required
def outcomes():
    records = MealWasteOutcome.query.order_by(MealWasteOutcome.created_at.desc()).limit(500).all()
    return render_template('meals/outcomes.html', outcomes=records)


@meals.route('/meals/insights')
@login_required
def insights():
    meal_slot = request.args.get('meal_slot', 'lunch')
    day_type = request.args.get('day_type', 'normal')
    expected_headcount = request.args.get('expected_headcount', 100, type=int)
    valid_slots = {'breakfast', 'lunch', 'dinner'}
    valid_day_types = {'normal', 'exam', 'holiday'}
    if meal_slot not in valid_slots or day_type not in valid_day_types or expected_headcount < 1:
        abort(400)

    settings = get_settings()
    rule_insights = build_historical_insights(
        meal_slot,
        day_type,
        expected_headcount,
        settings['historical_min_sample_size'],
    )
    completed_plans = MealPlan.query.filter(
        MealPlan.consumption_recorded_at.isnot(None)
    ).order_by(MealPlan.meal_date.desc()).limit(100).all()
    return render_template(
        'meals/insights.html',
        insights=rule_insights,
        completed_plans=completed_plans,
        meal_slot=meal_slot,
        day_type=day_type,
        expected_headcount=expected_headcount,
    )


@meals.route('/meals/settings', methods=['GET', 'POST'])
@login_required
@roles_required('manager', 'admin')
def settings():
    stored_settings = db.session.get(SystemSettings, 1)
    form = SystemSettingsForm(obj=stored_settings)
    if stored_settings is None and request.method == 'GET':
        for field_name, value in DEFAULT_SETTINGS.items():
            getattr(form, field_name).data = value

    if form.validate_on_submit():
        if form.default_buffer_percent.data > form.maximum_buffer_percent.data:
            form.default_buffer_percent.errors.append('Default buffer cannot exceed the maximum permitted buffer.')
        elif form.backup_alert_minutes.data >= form.pickup_window_minutes.data:
            form.backup_alert_minutes.errors.append('Backup alert must occur before the pickup deadline.')
        else:
            old_values = get_settings()
            new_values = {
                key: getattr(form, key).data
                for key in DEFAULT_SETTINGS
            }
            if stored_settings is None:
                stored_settings = SystemSettings(id=1, updated_by_id=current_user.id)
                db.session.add(stored_settings)
            for key, value in new_values.items():
                setattr(stored_settings, key, value)
            stored_settings.updated_by_id = current_user.id
            add_audit_log(
                actor_id=current_user.id,
                action='settings_updated',
                entity_type='system_settings',
                entity_id=1,
                previous_value=old_values,
                new_value=new_values,
            )
            db.session.commit()
            flash('Settings saved. They will apply to new meal plans; existing plans retain their saved settings.', 'success')
            return redirect(url_for('meals.settings'))
    return render_template('meals/settings.html', form=form)


@meals.route('/meals/audit')
@login_required
@roles_required('manager', 'admin')
def audit():
    entries = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(500).all()
    return render_template('meals/audit.html', entries=entries)


@meals.route('/meals/users')
@login_required
@roles_required('admin')
def user_access():
    users = User.query.order_by(User.username).all()
    role_forms = {user.id: UserRoleForm() for user in users}
    return render_template('meals/user_access.html', users=users, role_forms=role_forms)


@meals.route('/meals/users/<int:user_id>/role', methods=['POST'])
@login_required
@roles_required('admin')
def update_user_role(user_id):
    user = db.get_or_404(User, user_id)
    form = UserRoleForm()
    if user.id == current_user.id or user.role == 'admin':
        flash('Administrator accounts and your own account cannot be changed here.', 'danger')
    elif not form.validate_on_submit():
        flash('Role update was not saved. Select a role and provide a reason.', 'danger')
    else:
        previous_role = user.role
        user.role = form.role.data
        add_audit_log(
            actor_id=current_user.id,
            action='user_role_updated',
            entity_type='user',
            entity_id=user.id,
            previous_value={'role': previous_role},
            new_value={'role': user.role},
            reason=form.reason.data.strip(),
        )
        db.session.commit()
        flash('Access role updated and audited.', 'success')
    return redirect(url_for('meals.user_access'))
