from flask import render_template, jsonify
from flask_login import login_required
from app.ai import ai
from app.ai.forecasting import build_stock_forecast, build_stock_insights

@ai.route('/')
@login_required
def index():
    """
    Stock-planning overview with forecast and insight navigation.
    """
    return render_template('ai/index.html')

@ai.route('/forecast')
@login_required
def forecast():
    """
    Shows item-level 30-day demand estimates and stocking recommendations.
    """
    stock_forecast = build_stock_forecast()
    return render_template('ai/forecast.html', stock_forecast=stock_forecast)

@ai.route('/api/forecast-data')
@login_required
def forecast_data():
    """
    JSON API for item-level 30-day demand estimates and restock recommendations.
    """
    stock_forecast = build_stock_forecast()
    return jsonify({
        'forecast_days': stock_forecast['forecast_days'],
        'history_days': stock_forecast['history_days'],
        'items': [{
            'food_item_id': item['food_item_id'],
            'name': item['name'],
            'unit': item['unit'],
            'current_stock': item['current_stock'],
            'forecast_demand': item['forecast_demand'],
            'recommended_order_quantity': item['recommended_order_quantity'],
            'status': item['status'],
        } for item in stock_forecast['items']],
    })

@ai.route('/insights')
@login_required
def insights():
    """
    Displays recommendations derived from recorded sales and inventory.
    """
    stock_forecast = build_stock_forecast()
    insights_list = build_stock_insights(stock_forecast)
    return render_template(
        'ai/insights.html',
        insights=insights_list,
        stock_forecast=stock_forecast,
    )
