from math import isfinite

from flask import abort, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required
from app.inventory import inventory
from app.models import FoodItem, Inventory
from app.forms import FoodItemForm, InventoryForm
from app import db
from sqlalchemy import func


@inventory.route('/')
@login_required
def index():
    # Get all inventory records, newest first
    inventory_list = Inventory.query.order_by(Inventory.updated_at.desc()).all()
    return render_template('inventory/index.html', inventory_list=inventory_list)


@inventory.route('/add', methods=['GET', 'POST'])
@login_required
def add_inventory():
    form = InventoryForm()
    forecast_suggestion = False
    # Populate the food item dropdown with all food items
    form.food_item_id.choices = [(f.id, f.name + ' (' + f.unit + ')') for f in FoodItem.query.order_by('name').all()]
    if request.method == 'GET':
        raw_food_item_id = request.args.get('food_item_id')
        if raw_food_item_id is not None:
            try:
                food_item_id = int(raw_food_item_id)
            except ValueError:
                abort(400, description='food_item_id must be a valid item identifier.')
            if food_item_id not in {choice[0] for choice in form.food_item_id.choices}:
                abort(404, description='The requested food item does not exist.')
            form.food_item_id.data = food_item_id

        raw_quantity = request.args.get('quantity')
        if raw_quantity is not None:
            forecast_suggestion = True
            try:
                quantity = float(raw_quantity)
            except ValueError:
                abort(400, description='Suggested stock quantity must be numeric.')
            if not isfinite(quantity) or quantity < 0:
                abort(400, description='Suggested stock quantity must be zero or greater.')
            form.quantity.data = quantity

    if form.validate_on_submit():
        # Create a new inventory record using the form data
        new_record = Inventory(
            food_item_id=form.food_item_id.data,
            quantity=form.quantity.data,
            batch_number=form.batch_number.data,
            expiry_date=form.expiry_date.data,
            location=form.location.data or 'Main Warehouse'
        )
        db.session.add(new_record)
        db.session.commit()
        flash('Inventory record added successfully!', 'success')
        return redirect(url_for('inventory.index'))
    return render_template(
        'inventory/form.html',
        form=form,
        title='Add Inventory',
        forecast_suggestion=forecast_suggestion,
    )


@inventory.route('/edit/<int:record_id>', methods=['GET', 'POST'])
@login_required
def edit_inventory(record_id):
    # Find the inventory record or show a 404 page if it doesn't exist
    record = db.get_or_404(Inventory, record_id)
    form = InventoryForm(obj=record)
    form.food_item_id.choices = [(f.id, f.name + ' (' + f.unit + ')') for f in FoodItem.query.order_by('name').all()]
    if form.validate_on_submit():
        # Update every field with the new values from the form
        record.food_item_id = form.food_item_id.data
        record.quantity = form.quantity.data
        record.batch_number = form.batch_number.data
        record.expiry_date = form.expiry_date.data
        record.location = form.location.data
        db.session.commit()
        flash('Inventory updated!', 'success')
        return redirect(url_for('inventory.index'))
    return render_template('inventory/form.html', form=form, title='Edit Inventory')


@inventory.route('/delete/<int:record_id>', methods=['POST'])
@login_required
def delete_inventory(record_id):
    record = db.get_or_404(Inventory, record_id)
    # Remove the record from the database permanently
    db.session.delete(record)
    db.session.commit()
    flash('Inventory record deleted.', 'info')
    return redirect(url_for('inventory.index'))


@inventory.route('/food-items')
@login_required
def food_items():
    # Show all food items sorted alphabetically by name
    items = FoodItem.query.order_by(FoodItem.name).all()
    return render_template('inventory/food_items.html', items=items)


@inventory.route('/food-items/add', methods=['GET', 'POST'])
@login_required
def add_food_item():
    form = FoodItemForm()
    if form.validate_on_submit():
        # Save the new food item to the database
        new_item = FoodItem(
            name=form.name.data,
            category=form.category.data,
            unit=form.unit.data,
            unit_price=form.unit_price.data,
            minimum_stock=form.minimum_stock.data or 0,
            description=form.description.data
        )
        db.session.add(new_item)
        db.session.commit()
        flash('Food item added!', 'success')
        return redirect(url_for('inventory.food_items'))
    return render_template('inventory/food_item_form.html', form=form, title='Add Food Item')


@inventory.route('/food-items/edit/<int:item_id>', methods=['GET', 'POST'])
@login_required
def edit_food_item(item_id):
    item = db.get_or_404(FoodItem, item_id)
    form = FoodItemForm(obj=item)
    if form.validate_on_submit():
        # Update the food item with new values from the form
        item.name = form.name.data
        item.category = form.category.data
        item.unit = form.unit.data
        item.unit_price = form.unit_price.data
        item.minimum_stock = form.minimum_stock.data or 0
        item.description = form.description.data
        db.session.commit()
        flash('Food item updated!', 'success')
        return redirect(url_for('inventory.food_items'))
    return render_template('inventory/food_item_form.html', form=form, title='Edit Food Item')


@inventory.route('/food-items/delete/<int:item_id>', methods=['POST'])
@login_required
def delete_food_item(item_id):
    item = db.get_or_404(FoodItem, item_id)
    if item.inventory_records or item.sales or item.waste_records:
        flash('Food items linked to inventory, sales, or waste records cannot be deleted.', 'warning')
        return redirect(url_for('inventory.food_items'))

    db.session.delete(item)
    db.session.commit()
    flash('Food item deleted.', 'info')
    return redirect(url_for('inventory.food_items'))


@inventory.route('/low-stock')
@login_required
def low_stock():
    # Check every food item and find which ones are below their minimum stock level
    all_items = FoodItem.query.all()
    low_items = []
    for item in all_items:
        # Add up all inventory quantities for this food item across all batches/locations
        total_qty = db.session.query(func.sum(Inventory.quantity)).filter_by(food_item_id=item.id).scalar() or 0
        if total_qty < item.minimum_stock:
            # Calculate how much more we need to reach the minimum
            low_items.append({
                'item': item,
                'current_qty': round(total_qty, 2),
                'deficit': round(item.minimum_stock - total_qty, 2)
            })
    return render_template('inventory/low_stock.html', low_items=low_items)
