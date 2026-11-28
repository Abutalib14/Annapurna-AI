from flask import abort, redirect, render_template, request, url_for
from flask_login import login_required, current_user
from app.ai.forecasting import build_stock_forecast
from app.main import main
from app.models import (
    FoodItem,
    Inventory,
    MealPlan,
    MealWasteOutcome,
    Sale,
    SurplusBatch,
    User,
    Waste,
    utc_now,
)
from app import db
from datetime import date, datetime, time, timedelta
from sqlalchemy import func


@main.route('/')
def index():
    if current_user.is_authenticated:
        destination = 'meals.volunteer_hub' if current_user.role == 'volunteer' else 'main.dashboard'
        return redirect(url_for(destination))
    return render_template('main/landing.html')


@main.route('/home')
def home():
    if current_user.is_authenticated:
        destination = 'meals.volunteer_hub' if current_user.role == 'volunteer' else 'main.dashboard'
        return redirect(url_for(destination))
    return render_template('main/landing.html')


@main.route('/dashboard')
@login_required
def dashboard():
    # Count total food items in our master list
    total_items = FoodItem.query.count()

    # Find items where current stock is below the minimum required
    all_food_items = FoodItem.query.all()
    low_stock_items = []

    for item in all_food_items:
        # Get total quantity of this item across all inventory records
        total_qty = db.session.query(func.sum(Inventory.quantity)).filter_by(food_item_id=item.id).scalar() or 0

        if total_qty < item.minimum_stock:
            low_stock_items.append({'item': item, 'current_qty': total_qty})

    today = utc_now().date()
    date_range = request.args.get('range', '7d')
    range_labels = {
        'today': 'Today',
        '7d': 'Last 7 days',
        '30d': 'Last 30 days',
        '90d': 'Last 90 days',
        'month': 'This month',
        'custom': 'Custom range',
    }
    if date_range == 'today':
        start_date = end_date = today
    elif date_range == 'month':
        start_date, end_date = today.replace(day=1), today
    elif date_range == '30d':
        start_date, end_date = today - timedelta(days=29), today
    elif date_range == '90d':
        start_date, end_date = today - timedelta(days=89), today
    elif date_range == 'custom':
        try:
            start_date = date.fromisoformat(request.args.get('start_date', ''))
            end_date = date.fromisoformat(request.args.get('end_date', ''))
        except ValueError:
            abort(400, description='Custom dashboard filters require valid start_date and end_date values.')
        if start_date > end_date:
            abort(400, description='Dashboard start_date must not be after end_date.')
    elif date_range == '7d':
        start_date, end_date = today - timedelta(days=6), today
    else:
        abort(400, description='Unsupported dashboard date range.')

    if end_date == date.max:
        abort(400, description='Dashboard end_date is outside the supported range.')

    range_start = datetime.combine(start_date, time.min)
    range_end = datetime.combine(end_date + timedelta(days=1), time.min)
    sales_in_range = db.session.query(func.coalesce(func.sum(Sale.total_price), 0)).filter(
        Sale.sale_date >= range_start,
        Sale.sale_date < range_end,
    ).scalar() or 0
    recent_sales = Sale.query.filter(
        Sale.sale_date >= range_start,
        Sale.sale_date < range_end,
    ).order_by(Sale.sale_date.desc()).limit(5).all()
    sales_trend_rows = db.session.query(
        func.date(Sale.sale_date),
        func.sum(Sale.total_price),
    ).filter(
        Sale.sale_date >= range_start,
        Sale.sale_date < range_end,
    ).group_by(func.date(Sale.sale_date)).order_by(func.date(Sale.sale_date)).all()
    sales_chart_labels = [
        date.fromisoformat(str(day)).strftime('%d %b')
        for day, _ in sales_trend_rows
    ]
    sales_chart_data = [round(float(total or 0), 2) for _, total in sales_trend_rows]

    waste_in_range = db.session.query(func.coalesce(func.sum(Waste.quantity), 0)).filter(
        Waste.waste_date >= range_start,
        Waste.waste_date < range_end,
    ).scalar() or 0
    waste_totals = dict(db.session.query(
        Waste.reason,
        func.sum(Waste.quantity),
    ).filter(
        Waste.waste_date >= range_start,
        Waste.waste_date < range_end,
    ).group_by(Waste.reason).all())
    waste_reasons = ['Expired', 'Spoiled', 'Overcooked', 'Damaged', 'Other']
    waste_chart_data = [round(float(waste_totals.get(reason, 0) or 0), 2) for reason in waste_reasons]

    meal_slot = request.args.get('meal_slot', '')
    day_type = request.args.get('day_type', '')
    if meal_slot not in ('', 'breakfast', 'lunch', 'dinner'):
        abort(400, description='Unsupported meal slot filter.')
    if day_type not in ('', 'normal', 'exam', 'holiday'):
        abort(400, description='Unsupported day type filter.')

    meal_query = MealPlan.query.filter(MealPlan.meal_date.between(start_date, end_date))
    if meal_slot:
        meal_query = meal_query.filter_by(meal_slot=meal_slot)
    if day_type:
        meal_query = meal_query.filter_by(day_type=day_type)
    meal_plans = meal_query.order_by(MealPlan.meal_date, MealPlan.meal_slot).all()
    meal_plan_ids = [plan.id for plan in meal_plans]

    total_meals_planned = sum(plan.approved_prep_qty for plan in meal_plans)
    total_meals_prepared = sum(plan.actual_prepared_qty or 0 for plan in meal_plans)
    total_meals_consumed = sum(plan.actual_meals_consumed or 0 for plan in meal_plans)
    remaining_meals = sum(plan.remaining_meals or 0 for plan in meal_plans)
    shortage_events = sum(
        1 for plan in meal_plans
        if plan.actual_demand is not None and plan.actual_demand > plan.approved_prep_qty
    )
    surplus_events = sum(1 for plan in meal_plans if (plan.remaining_meals or 0) > 0)

    if meal_plan_ids:
        verified_donations = db.session.query(
            func.coalesce(func.sum(SurplusBatch.quantity), 0)
        ).filter(
            SurplusBatch.meal_plan_id.in_(meal_plan_ids),
            SurplusBatch.status == 'picked_up',
        ).scalar()
        pending_pickups = SurplusBatch.query.filter(
            SurplusBatch.meal_plan_id.in_(meal_plan_ids),
            SurplusBatch.status.in_(('pending', 'accepted', 'backup_alert')),
        ).count()
        outcome_totals = dict(db.session.query(
            MealWasteOutcome.outcome,
            func.sum(MealWasteOutcome.quantity),
        ).filter(
            MealWasteOutcome.meal_plan_id.in_(meal_plan_ids),
        ).group_by(MealWasteOutcome.outcome).all())
    else:
        verified_donations = pending_pickups = 0
        outcome_totals = {}
    composted_meals = outcome_totals.get('composted', 0) or 0
    discarded_meals = (outcome_totals.get('expired', 0) or 0) + (outcome_totals.get('rejected_safety', 0) or 0)
    meal_waste = composted_meals + discarded_meals

    plans_by_date = {}
    for plan in meal_plans:
        key = plan.meal_date.isoformat()
        daily = plans_by_date.setdefault(
            key,
            {'planned': 0, 'consumed': 0, 'shortages': 0, 'surpluses': 0},
        )
        daily['planned'] += plan.approved_prep_qty
        daily['consumed'] += plan.actual_meals_consumed or 0
        if plan.actual_demand is not None and plan.actual_demand > plan.approved_prep_qty:
            daily['shortages'] += 1
        if (plan.remaining_meals or 0) > 0:
            daily['surpluses'] += 1

    meal_chart_labels = sorted(plans_by_date)
    planned_chart_data = [plans_by_date[label]['planned'] for label in meal_chart_labels]
    consumed_chart_data = [plans_by_date[label]['consumed'] for label in meal_chart_labels]
    shortage_chart_data = [plans_by_date[label]['shortages'] for label in meal_chart_labels]
    surplus_chart_data = [plans_by_date[label]['surpluses'] for label in meal_chart_labels]
    slot_chart_data = [
        {
            'slot': slot,
            'planned': sum(plan.approved_prep_qty for plan in meal_plans if plan.meal_slot == slot),
            'consumed': sum(plan.actual_meals_consumed or 0 for plan in meal_plans if plan.meal_slot == slot),
        }
        for slot in ('breakfast', 'lunch', 'dinner')
    ]

    user_role_counts = {}
    total_users = 0
    stock_forecast = None
    if current_user.role == 'admin':
        user_role_counts = dict(db.session.query(User.role, func.count(User.id)).group_by(User.role).all())
        total_users = sum(user_role_counts.values())
        stock_forecast = build_stock_forecast()

    return render_template('main/dashboard.html',
        total_items=total_items,
        low_stock_count=len(low_stock_items),
        low_stock_items=low_stock_items,
        sales_in_range=round(float(sales_in_range), 2),
        waste_in_range=round(float(waste_in_range), 2),
        recent_sales=recent_sales,
        total_meals_planned=total_meals_planned,
        total_meals_prepared=total_meals_prepared,
        total_meals_consumed=total_meals_consumed,
        remaining_meals=remaining_meals,
        shortage_events=shortage_events,
        surplus_events=surplus_events,
        verified_donations=verified_donations,
        meal_waste=meal_waste,
        composted_meals=composted_meals,
        discarded_meals=discarded_meals,
        pending_pickups=pending_pickups,
        date_range=date_range,
        range_label=range_labels[date_range],
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        meal_slot=meal_slot,
        day_type=day_type,
        meal_chart_labels=meal_chart_labels,
        planned_chart_data=planned_chart_data,
        consumed_chart_data=consumed_chart_data,
        shortage_chart_data=shortage_chart_data,
        surplus_chart_data=surplus_chart_data,
        slot_chart_data=slot_chart_data,
        sales_chart_labels=sales_chart_labels,
        sales_chart_data=sales_chart_data,
        waste_reasons=waste_reasons,
        waste_chart_data=waste_chart_data,
        user_role_counts=user_role_counts,
        total_users=total_users,
        stock_forecast=stock_forecast,
    )
