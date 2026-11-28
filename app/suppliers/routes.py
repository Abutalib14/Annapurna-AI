from flask import render_template, redirect, url_for, flash
from flask_login import login_required
from app.suppliers import suppliers
from app.models import Supplier
from app.forms import SupplierForm
from app import db


@suppliers.route('/')
@login_required
def index():
    # Show all suppliers sorted alphabetically by name
    all_suppliers = Supplier.query.order_by(Supplier.name).all()
    return render_template('suppliers/index.html', suppliers=all_suppliers)


@suppliers.route('/add', methods=['GET', 'POST'])
@login_required
def add_supplier():
    form = SupplierForm()
    if form.validate_on_submit():
        # Save the new supplier to the database
        new_supplier = Supplier(
            name=form.name.data,
            contact_person=form.contact_person.data,
            email=form.email.data,
            phone=form.phone.data,
            address=form.address.data
        )
        db.session.add(new_supplier)
        db.session.commit()
        flash('Supplier added!', 'success')
        return redirect(url_for('suppliers.index'))
    return render_template('suppliers/form.html', form=form, title='Add Supplier')


@suppliers.route('/edit/<int:supplier_id>', methods=['GET', 'POST'])
@login_required
def edit_supplier(supplier_id):
    # Find the supplier or show 404 if they don't exist
    supplier = db.get_or_404(Supplier, supplier_id)
    form = SupplierForm(obj=supplier)
    if form.validate_on_submit():
        # Update the supplier's details with the new form values
        supplier.name = form.name.data
        supplier.contact_person = form.contact_person.data
        supplier.email = form.email.data
        supplier.phone = form.phone.data
        supplier.address = form.address.data
        db.session.commit()
        flash('Supplier updated!', 'success')
        return redirect(url_for('suppliers.index'))
    return render_template('suppliers/form.html', form=form, title='Edit Supplier')


@suppliers.route('/delete/<int:supplier_id>', methods=['POST'])
@login_required
def delete_supplier(supplier_id):
    supplier = db.get_or_404(Supplier, supplier_id)
    # Soft delete - mark as inactive instead of actually removing from the database
    # This way we keep the history of past dealings with this supplier
    supplier.is_active = False
    db.session.commit()
    flash('Supplier deactivated.', 'info')
    return redirect(url_for('suppliers.index'))
