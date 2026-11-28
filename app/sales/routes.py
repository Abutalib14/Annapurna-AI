from flask import render_template, redirect, url_for, flash, jsonify
from flask_login import login_required
from app.sales import sales
from app.models import FoodItem, Sale, utc_now
from app.forms import SaleForm
from app import db
from datetime import timedelta
from sqlalchemy import func


@sales.route('/')
@login_required
def index():
    # Get all sales records, most recent first
    all_sales = Sale.query.order_by(Sale.sale_date.desc()).all()
    # Add up the total_price of every sale to get overall revenue
    total_revenue = sum(s.total_price for s in all_sales)
    return render_template('sales/index.html', sales=all_sales, total_revenue=round(total_revenue, 2))


@sales.route('/add', methods=['GET', 'POST'])
@login_required
def add_sale():
    form = SaleForm()
    # Fill the dropdown with available food items and their units
    form.food_item_id.choices = [(f.id, f.name + ' (' + f.unit + ')') for f in FoodItem.query.order_by('name').all()]
    if form.validate_on_submit():
        # Calculate total price by multiplying quantity times unit price
        total = round(form.quantity.data * form.unit_price.data, 2)
        # Save the sale record to the database
        new_sale = Sale(
            food_item_id=form.food_item_id.data,
            quantity=form.quantity.data,
            unit_price=form.unit_price.data,
            total_price=total,
            notes=form.notes.data
        )
        db.session.add(new_sale)
        db.session.commit()
        flash('Sale recorded! Total: Rs ' + str(total), 'success')
        return redirect(url_for('sales.index'))
    return render_template('sales/form.html', form=form)


@sales.route('/delete/<int:sale_id>', methods=['POST'])
@login_required
def delete_sale(sale_id):
    sale = db.get_or_404(Sale, sale_id)
    db.session.delete(sale)
    db.session.commit()
    flash('Sale record deleted.', 'info')
    return redirect(url_for('sales.index'))


@sales.route('/api/chart-data')
@login_required
def chart_data():
    # Return last 7 days of daily sales totals for the dashboard chart
    labels = []
    data = []
    for i in range(6, -1, -1):
        # Calculate the start and end of each day going back 6 days
        day = utc_now() - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day.replace(hour=23, minute=59, second=59)
        # Sum all sales that happened within that day
        total = db.session.query(func.sum(Sale.total_price)).filter(
            Sale.sale_date.between(day_start, day_end)
        ).scalar() or 0
        labels.append(day.strftime('%d %b'))
        data.append(round(total, 2))
    return jsonify({'labels': labels, 'data': data})


@sales.route('/api/item-price/<int:item_id>')
@login_required
def item_price(item_id):
    # Return the unit price of a food item so JavaScript can auto-fill the price field
    item = db.get_or_404(FoodItem, item_id)
    return jsonify({'unit_price': item.unit_price, 'unit': item.unit})
