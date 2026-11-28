from flask import render_template, redirect, url_for, flash, jsonify
from flask_login import login_required
from app.waste import waste
from app.models import FoodItem, Waste
from app.forms import WasteForm
from app import db
from sqlalchemy import func


@waste.route('/')
@login_required
def index():
    # Get all waste records, most recent first
    waste_records = Waste.query.order_by(Waste.waste_date.desc()).all()
    return render_template('waste/index.html', waste_records=waste_records)


@waste.route('/add', methods=['GET', 'POST'])
@login_required
def add_waste():
    form = WasteForm()
    # Populate the food item dropdown so the user can pick what was wasted
    form.food_item_id.choices = [(f.id, f.name + ' (' + f.unit + ')') for f in FoodItem.query.order_by('name').all()]
    if form.validate_on_submit():
        # Save the waste entry to the database
        new_waste = Waste(
            food_item_id=form.food_item_id.data,
            quantity=form.quantity.data,
            reason=form.reason.data,
            notes=form.notes.data
        )
        db.session.add(new_waste)
        db.session.commit()
        flash('Waste record logged.', 'success')
        return redirect(url_for('waste.index'))
    return render_template('waste/form.html', form=form)


@waste.route('/delete/<int:waste_id>', methods=['POST'])
@login_required
def delete_waste(waste_id):
    record = db.get_or_404(Waste, waste_id)
    db.session.delete(record)
    db.session.commit()
    flash('Waste record deleted.', 'info')
    return redirect(url_for('waste.index'))


@waste.route('/api/chart-data')
@login_required
def chart_data():
    # Group waste by reason for the dashboard doughnut chart
    reasons = ['Expired', 'Spoiled', 'Overcooked', 'Damaged', 'Other']
    data = []
    for reason in reasons:
        # Sum all waste quantities for this reason category
        total = db.session.query(func.sum(Waste.quantity)).filter_by(reason=reason).scalar() or 0
        data.append(round(total, 2))
    return jsonify({'labels': reasons, 'data': data})
