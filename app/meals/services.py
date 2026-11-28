import json
import math
from datetime import timedelta

from sqlalchemy import func

from app import db
from app.models import AuditLog, MealPlan, MealWasteOutcome, SurplusBatch, SystemSettings, utc_now


DEFAULT_SETTINGS = {
    'default_buffer_percent': 5.0,
    'surplus_threshold': 15,
    'pickup_window_minutes': 90,
    'backup_alert_minutes': 15,
    'maximum_buffer_percent': 50.0,
    'historical_min_sample_size': 3,
}


def get_settings():
    settings = db.session.get(SystemSettings, 1)
    if settings is None:
        return DEFAULT_SETTINGS.copy()
    return {
        key: getattr(settings, key)
        for key in DEFAULT_SETTINGS
    }


def calculate_recommended_prep_qty(expected_headcount, buffer_percent, maximum_buffer_percent):
    if not isinstance(expected_headcount, int) or expected_headcount <= 0:
        raise ValueError('Expected headcount must be a positive whole number.')
    if not math.isfinite(buffer_percent) or buffer_percent < 0:
        raise ValueError('Safety buffer must be a non-negative number.')
    if buffer_percent > maximum_buffer_percent:
        raise ValueError('Safety buffer exceeds the configured maximum.')
    return math.ceil(expected_headcount * (1 + buffer_percent / 100))


def build_historical_insights(meal_slot, day_type, expected_headcount, minimum_sample_size):
    tolerance = max(1, math.ceil(expected_headcount * 0.2))
    comparable = MealPlan.query.filter(
        MealPlan.meal_slot == meal_slot,
        MealPlan.day_type == day_type,
        MealPlan.expected_headcount.between(
            max(1, expected_headcount - tolerance),
            expected_headcount + tolerance,
        ),
        MealPlan.consumption_recorded_at.isnot(None),
    ).order_by(MealPlan.meal_date.desc()).limit(100).all()

    sample_size = len(comparable)
    minimum_sample_size = max(3, minimum_sample_size)
    if sample_size < minimum_sample_size:
        return []

    insights = []
    significant_surpluses = [
        plan for plan in comparable
        if (plan.remaining_meals or 0) >= max(1, math.ceil(plan.approved_prep_qty * 0.1))
    ]
    shortages = [
        plan for plan in comparable
        if plan.actual_demand is not None and plan.actual_demand > plan.approved_prep_qty
    ]

    if len(significant_surpluses) >= 3 and len(significant_surpluses) / sample_size >= 0.5:
        insights.append({
            'title': 'Recurring surplus warning',
            'text': 'Similar completed meals often had at least 10% of the approved preparation left over. Review the headcount before confirming this plan.',
            'sample_size': sample_size,
            'evidence_count': len(significant_surpluses),
        })

    if len(shortages) >= 3 and len(shortages) / sample_size >= 0.5:
        insights.append({
            'title': 'Shortage risk',
            'text': 'Similar completed meals repeatedly had demand above the approved preparation. Consider reviewing the estimate or safety buffer.',
            'sample_size': sample_size,
            'evidence_count': len(shortages),
        })

    if day_type == 'exam':
        normal_meals = MealPlan.query.filter(
            MealPlan.meal_slot == meal_slot,
            MealPlan.day_type == 'normal',
            MealPlan.expected_headcount.between(
                max(1, expected_headcount - tolerance),
                expected_headcount + tolerance,
            ),
            MealPlan.consumption_recorded_at.isnot(None),
            MealPlan.actual_attendance.isnot(None),
        ).order_by(MealPlan.meal_date.desc()).limit(100).all()
        exam_meals = [
            plan for plan in comparable
            if plan.actual_attendance is not None
        ]
        if len(normal_meals) >= minimum_sample_size and len(exam_meals) >= minimum_sample_size:
            exam_rate = sum(plan.actual_attendance / plan.expected_headcount for plan in exam_meals) / len(exam_meals)
            normal_rate = sum(plan.actual_attendance / plan.expected_headcount for plan in normal_meals) / len(normal_meals)
            if exam_rate < normal_rate * 0.8:
                insights.append({
                    'title': 'Exam-day attendance pattern',
                    'text': 'Recorded exam-day attendance has been lower than comparable normal days. Review the attendance estimate before confirming.',
                    'sample_size': len(exam_meals),
                    'evidence_count': len(exam_meals),
                })

    return insights


def add_audit_log(actor_id, action, entity_type, entity_id, previous_value=None, new_value=None, reason=''):
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        previous_value=json.dumps(previous_value, sort_keys=True) if previous_value is not None else None,
        new_value=json.dumps(new_value, sort_keys=True) if new_value is not None else None,
        reason=reason,
    )
    db.session.add(entry)
    return entry


def refresh_batch_statuses(now=None):
    now = now or utc_now()
    open_batches = SurplusBatch.query.filter(
        SurplusBatch.status.in_(('pending', 'accepted', 'backup_alert'))
    ).all()
    changed = False

    for batch in open_batches:
        previous_status = batch.status
        if batch.pickup_deadline <= now:
            batch.status = 'expired'
        elif batch.status != 'backup_alert' and batch.pickup_deadline <= now + timedelta(minutes=batch.backup_alert_minutes):
            batch.status = 'backup_alert'

        if batch.status != previous_status:
            add_audit_log(
                actor_id=None,
                action='status_updated',
                entity_type='surplus_batch',
                entity_id=batch.id,
                previous_value={'status': previous_status},
                new_value={'status': batch.status},
                reason='Automatic pickup deadline check',
            )
            changed = True

    if changed:
        db.session.commit()


def available_surplus_for_plan(meal_plan):
    if meal_plan.remaining_meals is None:
        return 0
    allocated_to_batches = db.session.query(
        func.coalesce(func.sum(SurplusBatch.quantity), 0)
    ).filter_by(meal_plan_id=meal_plan.id).scalar()
    allocated_to_outcomes = db.session.query(
        func.coalesce(func.sum(MealWasteOutcome.quantity), 0)
    ).filter_by(meal_plan_id=meal_plan.id, surplus_batch_id=None).scalar()
    return max(0, meal_plan.remaining_meals - allocated_to_batches - allocated_to_outcomes)
