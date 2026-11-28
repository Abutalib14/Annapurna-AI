from datetime import datetime, time, timedelta

from sqlalchemy import func

from app import db
from app.models import FoodItem, Inventory, Sale, utc_now


def build_stock_forecast(days=30, history_days=90, as_of=None):
    if days < 1 or history_days < 1:
        raise ValueError('Forecast and history windows must be positive.')

    today = as_of or utc_now().date()
    history_start_date = today - timedelta(days=history_days - 1)
    history_start = datetime.combine(history_start_date, time.min)
    history_end = datetime.combine(today + timedelta(days=1), time.min)

    sales_by_item = {
        food_item_id: (float(quantity or 0), int(sale_count))
        for food_item_id, quantity, sale_count in db.session.query(
            Sale.food_item_id,
            func.sum(Sale.quantity),
            func.count(Sale.id),
        ).filter(
            Sale.sale_date >= history_start,
            Sale.sale_date < history_end,
        ).group_by(Sale.food_item_id).all()
    }
    stock_by_item = {
        food_item_id: float(quantity or 0)
        for food_item_id, quantity in db.session.query(
            Inventory.food_item_id,
            func.sum(Inventory.quantity),
        ).group_by(Inventory.food_item_id).all()
    }

    items = []
    for food_item in FoodItem.query.order_by(FoodItem.name).all():
        history_quantity, sales_count = sales_by_item.get(food_item.id, (0.0, 0))
        current_stock = max(0.0, stock_by_item.get(food_item.id, 0.0))
        minimum_stock = max(0.0, float(food_item.minimum_stock or 0))
        has_history = sales_count > 0
        average_daily_sales = history_quantity / history_days if has_history else None
        forecast_demand = round(average_daily_sales * days, 2) if has_history else None
        target_stock = round(minimum_stock + (forecast_demand or 0), 2)
        recommended_order_quantity = round(max(0.0, target_stock - current_stock), 2)

        if current_stock < minimum_stock:
            status = 'urgent'
            if has_history:
                action = 'Below minimum. Replenish toward the 30-day target.'
            else:
                action = 'Below minimum. Replenish to the minimum; demand history is unavailable.'
        elif not has_history:
            status = 'no_history'
            action = 'No recent sales. Check usage and record sales before relying on an estimate.'
        elif recommended_order_quantity > 0:
            status = 'restock'
            action = 'Plan a restock to cover estimated demand and the minimum buffer.'
        else:
            status = 'covered'
            action = 'Recorded stock covers estimated demand and the minimum buffer.'

        items.append({
            'food_item_id': food_item.id,
            'name': food_item.name,
            'category': food_item.category,
            'unit': food_item.unit,
            'current_stock': round(current_stock, 2),
            'minimum_stock': round(minimum_stock, 2),
            'history_quantity': round(history_quantity, 2),
            'sales_count': sales_count,
            'average_daily_sales': round(average_daily_sales, 3) if has_history else None,
            'forecast_demand': forecast_demand,
            'target_stock': target_stock,
            'recommended_order_quantity': recommended_order_quantity,
            'days_of_stock': round(current_stock / average_daily_sales, 1)
            if average_daily_sales else None,
            'status': status,
            'action': action,
        })

    priority = {'urgent': 0, 'restock': 1, 'no_history': 2, 'covered': 3}
    items.sort(key=lambda item: (
        priority[item['status']],
        -item['recommended_order_quantity'],
        item['name'].casefold(),
    ))
    action_items = [item for item in items if item['status'] in ('urgent', 'restock')]
    summary = {
        'items_tracked': len(items),
        'items_with_history': sum(1 for item in items if item['sales_count']),
        'items_needing_restock': len(action_items),
        'items_below_minimum': sum(1 for item in items if item['status'] == 'urgent'),
        'items_without_history': sum(1 for item in items if not item['sales_count']),
    }
    return {
        'forecast_days': days,
        'history_days': history_days,
        'history_start': history_start_date.isoformat(),
        'as_of': today.isoformat(),
        'forecast_end': (today + timedelta(days=days)).isoformat(),
        'items': items,
        'action_items': action_items,
        'summary': summary,
    }


def build_stock_insights(forecast):
    summary = forecast['summary']
    insights = []
    if summary['items_below_minimum']:
        count = summary['items_below_minimum']
        insights.append({
            'icon': 'fa-triangle-exclamation',
            'title': 'Review below-minimum stock',
            'text': '{} item{} below minimum. Check the suggested quantities and confirm physical stock before ordering.'.format(
                count,
                '' if count == 1 else 's',
            ),
        })
    if summary['items_needing_restock'] > summary['items_below_minimum']:
        count = summary['items_needing_restock'] - summary['items_below_minimum']
        insights.append({
            'icon': 'fa-boxes-stacked',
            'title': 'Plan replenishment',
            'text': '{} additional item{} may not cover estimated 30-day demand plus the minimum-stock buffer.'.format(
                count,
                '' if count == 1 else 's',
            ),
        })
    if summary['items_without_history']:
        count = summary['items_without_history']
        insights.append({
            'icon': 'fa-circle-question',
            'title': 'Improve forecast coverage',
            'text': '{} item{} have no sales recorded in the last {} days, so demand estimates are withheld. Record sales or verify usage manually.'.format(
                count,
                '' if count == 1 else 's',
                forecast['history_days'],
            ),
        })
    if not insights:
        insights.append({
            'icon': 'fa-circle-check',
            'title': 'No immediate restock actions',
            'text': 'Recorded stock covers estimated demand and minimum levels for items with recent sales history.',
        })
    return insights
