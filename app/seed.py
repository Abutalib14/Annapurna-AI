"""
Annapurna AI - Database Seeder
Fills the SQLite database with realistic demo data for presentations and testing.
Admin credentials:
Email: admin@annapurna.ai
Password: admin123
"""

from datetime import datetime, timedelta
import random
from app import db
from app.models import User, FoodItem, Inventory, Sale, Supplier, Waste

def seed_demo_data():
    print("🌱 Seeding database with demo data...")

    # 1. Create Default Admin User
    admin = User(
        username="admin",
        email="admin@annapurna.ai",
        role="admin"
    )
    admin.set_password("admin123")
    db.session.add(admin)
    db.session.commit()

    # 2. Master Food Items (Catalog)
    # (name, category, unit, unit_price, minimum_stock)
    food_data = [
        ("Basmati Rice", "Grains", "kg", 85.0, 50.0),
        ("Whole Wheat Flour (Atta)", "Grains", "kg", 42.0, 100.0),
        ("Fresh Tomatoes", "Vegetables", "kg", 30.0, 25.0),
        ("Red Onions", "Vegetables", "kg", 28.0, 35.0),
        ("Potatoes", "Vegetables", "kg", 22.0, 40.0),
        ("Fresh Chicken", "Protein", "kg", 220.0, 15.0),
        ("Fresh Paneer", "Dairy", "kg", 340.0, 12.0),
        ("Full Cream Milk", "Dairy", "litre", 62.0, 50.0),
        ("Pure Mustard Oil", "Oil", "litre", 175.0, 20.0),
        ("Turmeric Powder", "Spices", "kg", 160.0, 5.0),
        ("Whole Cumin Seeds", "Spices", "kg", 290.0, 5.0),
        ("Toor Dal (Arhar)", "Legumes", "kg", 130.0, 30.0),
        ("Chana Dal", "Legumes", "kg", 98.0, 25.0),
        ("Refined Sugar", "Sweeteners", "kg", 44.0, 40.0),
        ("Iodized Salt", "Condiments", "kg", 20.0, 20.0),
    ]

    food_items = []
    for name, category, unit, price, min_stock in food_data:
        item = FoodItem(
            name=name,
            category=category,
            unit=unit,
            unit_price=price,
            minimum_stock=min_stock,
            description=f"Standard commercial kitchen {name.lower()}."
        )
        db.session.add(item)
        food_items.append(item)
    db.session.commit()

    # 3. Suppliers
    suppliers_data = [
        ("Sharma Fresh Agro Traders", "Ramesh Sharma", "ramesh@sharmafresh.com", "+91 98765 43210", "Shop 14, Main Mandi, Delhi"),
        ("Punjab Grain Wholesalers", "Gurpreet Singh", "gurpreet@punjabgrains.com", "+91 99887 76655", "Grain Market Yard, Amritsar"),
        ("Malabar Spice Route Co.", "Meena Patel", "meena@malabarspices.com", "+91 88776 65544", "Plot 42, Spice Bazaar, Mumbai"),
        ("Govardhan Dairy Cooperative", "Suresh Kumar", "suresh@govardhandairy.com", "+91 77665 54433", "Dairy Colony Road, Pune"),
    ]

    for name, contact, email, phone, addr in suppliers_data:
        supplier = Supplier(
            name=name,
            contact_person=contact,
            email=email,
            phone=phone,
            address=addr,
            is_active=True
        )
        db.session.add(supplier)
    db.session.commit()

    # 4. Inventory Records
    # Create realistic quantities for each item; make 2-3 items slightly below minimum stock to demonstrate low-stock alert
    for idx, item in enumerate(food_items):
        if idx in [2, 5]:  # Tomatoes and Chicken below minimum stock
            qty = round(item.minimum_stock * 0.4, 1)
        else:
            qty = round(random.uniform(item.minimum_stock * 1.2, item.minimum_stock * 2.8), 1)

        exp_date = datetime.now() + timedelta(days=random.randint(10, 90))
        batch = f"BATCH-{random.randint(1000, 9999)}"

        inv = Inventory(
            food_item_id=item.id,
            quantity=qty,
            batch_number=batch,
            expiry_date=exp_date,
            location="Cold Storage Unit A" if item.category in ["Dairy", "Protein"] else "Main Pantry Shelf B"
        )
        db.session.add(inv)
    db.session.commit()

    # 5. Historical Sales (Last 60 Days)
    now = datetime.now()
    for days_ago in range(60, 0, -1):
        sale_date = now - timedelta(days=days_ago, hours=random.randint(1, 10))
        # 3 to 7 sales per day
        num_sales = random.randint(3, 7)
        for _ in range(num_sales):
            item = random.choice(food_items)
            qty = round(random.uniform(1.0, 8.0), 1)
            total = round(qty * item.unit_price, 2)
            sale = Sale(
                food_item_id=item.id,
                quantity=qty,
                unit_price=item.unit_price,
                total_price=total,
                sale_date=sale_date,
                notes="Daily kitchen POS sale"
            )
            db.session.add(sale)
    db.session.commit()

    # 6. Waste Tracking (Last 30 Days)
    waste_reasons = ["Expired", "Spoiled", "Overcooked", "Damaged", "Other"]
    for days_ago in range(30, 0, -1):
        if random.random() < 0.6:  # 60% probability of waste logged on a day
            waste_date = now - timedelta(days=days_ago, hours=random.randint(2, 8))
            item = random.choice(food_items)
            qty = round(random.uniform(0.5, 4.0), 1)
            reason = random.choice(waste_reasons)
            w = Waste(
                food_item_id=item.id,
                quantity=qty,
                reason=reason,
                waste_date=waste_date,
                notes=f"Kitchen log: {reason.lower()} during inspection"
            )
            db.session.add(w)
    db.session.commit()

    print("✅ Seed data populated successfully!")
