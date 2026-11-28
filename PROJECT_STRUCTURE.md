# Annapurna AI — Project Documentation & Guide for Hackathons

Welcome to **Annapurna AI**! This document is written specifically for you as a BCA student, so you can thoroughly understand, explain, modify, and present this project with confidence in front of hackathon judges.

---

## 1. What is Annapurna AI?

**Annapurna AI** is a smart food inventory and demand forecasting management system built for commercial kitchens, hostels, college canteens, and restaurants. 

Traditional kitchens often suffer from two major problems:
1. **Food stock-outs**: Running out of critical ingredients during peak meal hours.
2. **Food waste & spoilage**: Over-purchasing perishable items (tomatoes, dairy, poultry) that expire before being used.

Annapurna AI combines **inventory tracking** with a transparent, sales-history-based 30-day demand estimate. It highlights possible restock needs, tracks food waste reasons, and helps kitchen teams review stocking actions before ordering.

---

## 2. Technology Stack

Everything is built using standard, widely respected open-source technologies:

| Layer | Technology | Why We Chose It |
|---|---|---|
| **Backend** | Python 3 + Flask 3.0 | Lightweight, easy to understand, industry standard for web development |
| **Database** | SQLite + SQLAlchemy ORM | Zero-configuration file database; no complex server setup needed |
| **Authentication** | Flask-Login + Werkzeug | Secure session handling with salted password hashing |
| **Forms & Validation** | Flask-WTF + WTForms | Clean validation for user inputs with CSRF protection |
| **Stock Forecasting** | SQLAlchemy aggregation + recorded sales | Projects 30-day item demand from the previous 90 days and compares it with inventory and minimum-stock levels |
| **Frontend Styling** | Custom CSS3 + Design System | Fast loading, no bloated external frameworks, clean saffron/forest-green theme |
| **Data Visualization** | Chart.js 4.4 (CDN) | Interactive bar, line, and doughnut charts directly in browser |
| **Iconography** | Font Awesome 6.5 (CDN) | Clear visual indicators for kitchen staff |

---

## 3. How to Install and Run Locally

Follow these simple steps in your terminal or PowerShell:

### Step 1: Open the Project Directory
```powershell
cd "C:\Users\Madhav\Downloads\FOOd MNGMT11\FOOd MNGMT"
```

### Step 2: Create and Activate a Python Virtual Environment
```powershell
# Create the virtual environment folder (.venv)
python -m venv .venv

# Activate it on Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

### Step 3: Install Required Dependencies
```powershell
pip install -r requirements.txt
```

### Step 4: Run the Application
```powershell
python run.py
```

### Step 5: Open in Your Browser
Open your browser and navigate to:
```
http://127.0.0.1:5000
```

---

## 4. Default Login Credentials

The application automatically creates an admin account and fills sample data on the very first startup:

- **Email**: `admin@annapurna.ai`
- **Password**: `admin123`
- **Role**: `admin`

*(You can also click "Create Account" on the login page to register a new staff account.)*

---

## 5. Complete Project File & Folder Map

```
FOOd MNGMT/
├── .env                       # Environment variables (secret key, debug mode)
├── config.py                  # Flask configuration class
├── requirements.txt           # Python package dependencies
├── run.py                     # Main application entry point (starts server & auto-seeds)
├── PROJECT_STRUCTURE.md       # Complete project manual & hackathon presentation guide
│
├── app/                       # Core Flask application package
│   ├── __init__.py            # Application factory (create_app), initializes DB & Login
│   ├── models.py              # SQLAlchemy database tables, including user feedback and operational records
│   ├── forms.py               # WTForms input validation forms
│   ├── seed.py                # Populates realistic demo records (items, sales, waste, suppliers)
│   │
│   ├── ai/                    # Sales-history-based stock planning
│   │   ├── __init__.py        # Blueprint definition for '/ai'
│   │   ├── forecasting.py     # 90-day sales aggregation and 30-day stocking recommendations
│   │   └── routes.py          # Forecast pages, item-level JSON data, and stock insights
│   │
│   ├── auth/                  # User login, logout, registration
│   │   ├── __init__.py        # Blueprint definition for '/auth'
│   │   └── routes.py          # Login, logout, register route handlers
│   │
│   ├── main/                  # Core dashboard & landing
│   │   ├── __init__.py        # Blueprint definition
│   │   └── routes.py          # Dashboard with live KPI metrics and recent sales
│   │
│   ├── inventory/             # Stock & master food items
│   │   ├── __init__.py        # Blueprint definition for '/inventory'
│   │   └── routes.py          # CRUD for inventory batches, food items & low-stock alerts
│   │
│   ├── sales/                 # Kitchen sales and revenue
│   │   ├── __init__.py        # Blueprint definition for '/sales'
│   │   └── routes.py          # Recording sales, revenue calculation & 7-day chart API
│   │
│   ├── suppliers/             # Vendor directory
│   │   ├── __init__.py        # Blueprint definition for '/suppliers'
│   │   └── routes.py          # CRUD for supplier contacts and mandi addresses
│   │
│   ├── waste/                 # Food waste tracking
│   │   ├── __init__.py        # Blueprint definition for '/waste'
│   │   └── routes.py          # Waste logging, categorization & reason breakdown API
│   │
│   ├── feedback/              # User feedback, complaints, reviews, and safety guidance
│   │   ├── __init__.py        # Blueprint definition
│   │   ├── forms.py           # Submission and administrator review forms
│   │   └── routes.py          # User submissions, private history, admin review, and food-safety guide
│   │
│   └── errors/                # HTTP error handlers
│       ├── __init__.py        # Blueprint definition
│       └── handlers.py        # Custom 404 and 500 error pages
│
└── templates/                 # Jinja2 HTML templates
    ├── base.html              # Master layout containing design system, sidebar, and styles
    ├── auth/
    │   ├── login.html         # Branded login card with demo credentials box
    │   └── register.html      # Account registration card
    ├── main/
    │   └── dashboard.html     # KPI metric cards, recent sales, low stock alerts, Chart.js graphs
    ├── inventory/
    │   ├── index.html         # Active inventory batch list with stock status badges
    │   ├── form.html          # Add / Edit inventory batch form
    │   ├── food_items.html    # Master food catalog table
    │   ├── food_item_form.html# Add / Edit food item definition form
    │   └── low_stock.html     # Dedicated alert screen highlighting stock deficits
    ├── sales/
    │   ├── index.html         # Sales history register with total revenue counter
    │   └── form.html          # Sale entry form with JavaScript live price auto-calculator
    ├── suppliers/
    │   ├── index.html         # Suppliers directory list
    │   └── form.html          # Add / Edit supplier form
    ├── waste/
    │   ├── index.html         # Waste logbook with reason badges
    │   └── form.html          # Log discarded food form with reason dropdown
    ├── ai/
    │   ├── index.html         # AI overview and feature cards
    │   ├── forecast.html      # 30-day item-level demand and stocking guide
    │   └── insights.html      # Sales- and inventory-based stock recommendations
    ├── feedback/
    │   ├── submit.html        # User feedback, complaints, reviews, and personal status history
    │   ├── review.html        # Administrator review queue and responses
    │   └── food_safety.html   # Practical food hygiene and safety guidance
    └── errors/
        ├── 404.html           # Friendly "Page Not Found" screen
        └── 500.html           # "Internal Server Error" screen with rollback note
```

---

## 6. Feature Guide: How Each Feature Works

### Feature 1: User Authentication & Role Protection
- **Why it's needed**: Restricts inventory updates and sales logging to authenticated kitchen staff and administrators.
- **Frontend**: `templates/auth/login.html`, `templates/auth/register.html`
- **Backend Route**: `app/auth/routes.py` (`/auth/login`, `/auth/logout`, `/auth/register`)
- **Database Model**: `User` table (stores hashed password via `generate_password_hash`).
- **How it works**: Uses `Flask-Login`. When you submit the form, `User.query.filter_by(email=...)` finds the record, `check_password()` verifies the bcrypt hash, and `login_user(user)` stores the session in an encrypted cookie.

### Feature 2: Operational Dashboard with Visual KPI Cards
- **Why it's needed**: Gives the head chef an instant 5-second pulse check of the kitchen status every morning.
- **Frontend**: `templates/main/dashboard.html`
- **Backend Route**: `app/main/routes.py` (`/dashboard`)
- **Database Model**: Queries `FoodItem`, `Inventory`, `Sale`, and `Waste`.
- **How it works**: 
  - Applies the selected date range to sales, waste, and meal metrics.
  - Queries low-stock items where current total quantity is below minimum stock threshold.
  - Shows an administrator-only 30-day item-level stock outlook with prefilled inventory-entry actions.

### Feature 3: Low-Stock Early Warning System
- **Why it's needed**: Prevents emergency ingredient shortages during lunch and dinner services.
- **Frontend**: `templates/inventory/low_stock.html`
- **Backend Route**: `app/inventory/routes.py` (`/inventory/low-stock`)
- **Database Model**: `FoodItem` (minimum_stock) & `Inventory` (quantity).
- **How it works**: For each food item, SQLAlchemy calculates the sum of all inventory batches. If `current_qty < minimum_stock`, the deficit (`minimum_stock - current_qty`) is computed and displayed in a red warning row with a one-click "Reorder Stock" button.

### Feature 4: Live Price Calculation in Sales Recording
- **Why it's needed**: Prevents manual calculation mistakes when kitchen staff record food orders.
- **Frontend**: `templates/sales/form.html`
- **Backend Route**: `app/sales/routes.py` (`/sales/add` and API `/sales/api/item-price/<id>`)
- **Database Model**: `Sale` and `FoodItem`.
- **How it works**: When the user selects a food item in the dropdown, clean JavaScript executes a `fetch()` request to `/sales/api/item-price/<id>`, retrieves the unit price, auto-fills the price input, and calculates `total = quantity * unit_price` in real time.

### Feature 5: Sales-Based 30-Day Stock Forecast
- **Why it's needed**: A kitchen needs a practical estimate of upcoming item demand and a clear comparison with current stock before deciding what to replenish.
- **Frontend**: `templates/ai/forecast.html`, `templates/ai/index.html`
- **Backend Route**: `app/ai/routes.py` (`/ai/forecast`, `/ai/api/forecast-data`)
- **Forecast Module**: `app/ai/forecasting.py` (`build_stock_forecast`)
- **How it works**: Estimates demand from recorded item sales during the last 90 days, adds each item's minimum-stock level as a buffer, then compares the target with inventory on record. Items without recent sales do not receive an invented demand value. Suggested quantities are prefilled in the inventory form for review.

### Feature 6: User Feedback, Complaints, and Food Safety
- **Why it's needed**: Gives every signed-in role a clear way to share feedback, report a concern, or leave a rated review, while making practical food-safety reminders easy to find.
- **Frontend**: `templates/feedback/submit.html`, `templates/feedback/review.html`, `templates/feedback/food_safety.html`
- **Backend Routes**: `app/feedback/routes.py` (`/feedback`, `/feedback/review`, and `/food-safety`)
- **Database Model**: `UserFeedback` stores the submitter, message type, subject, details, optional rating, review status, and staff response.
- **How it works**: Users can see only their own submissions and any response. Administrators can review and update statuses in the feedback queue. All signed-in roles can open the food-safety guide; immediate risks should still be reported directly to responsible staff, and local regulations take precedence.

---

## 7. How the Stock Forecast Works

The forecast in `app/ai/forecasting.py` is based on the application's recorded `Sale` and `Inventory` rows; it does not train a machine-learning model or generate synthetic sales.

1. **History window**: Sum each food item's sales quantity over the previous 90 calendar days.
2. **Demand estimate**: Divide that quantity by 90 to get an average daily rate, then multiply by 30 for estimated demand over the next 30 days.
3. **Stock target**: Add the item's configured `minimum_stock` to the demand estimate.
4. **Suggested action**: Compare that target with inventory quantity on record. Below-minimum items are prioritized; items without recent sales are flagged and receive no demand estimate.

These are planning estimates, not purchase orders. Teams should confirm physical stock, expiry dates, supplier lead times, and upcoming events before ordering. Recorded sales are a demand proxy and may not include unlogged ingredient usage.

---

## 8. How to Present This Project to Hackathon Judges

When the judges visit your table, use this confident 2-minute elevator pitch:

> *"Respected judges, we built **Annapurna AI** to help reduce food waste and stock-outs in institutional and commercial kitchens.*
> 
> *Our project has two pillars:*
> 1. *First, a **real-time kitchen management portal** where staff record inventory batches with expiry dates, track daily sales with auto-calculated billing, and log kitchen waste by specific reasons (expired, spoiled, or overcooked).*
> 2. *Second, a transparent 30-day stock-planning estimate based on each item's recent recorded sales, current inventory, and configured minimum stock. It suggests quantities for staff to review before replenishing.*
> 
> *Everything is built from scratch with clean, modular Python Flask, SQLAlchemy, and interactive Chart.js visualizations, making it both production-ready and beginner-friendly to explain."*

### Key Judge Questions & How to Answer:

- **Judge**: *"How is the demand estimate calculated?"*
  - **Your Answer**: *"It uses recorded sales quantities over the previous 90 days to calculate an average daily rate, projects that rate across 30 days, and compares the result with inventory on record and the item's minimum-stock buffer. Items without recent sales are flagged instead of receiving an invented estimate."*

- **Judge**: *"How does the application prevent stockouts?"*
  - **Your Answer**: *"Every food item has a configurable `minimum_stock` threshold. Our system aggregates all available inventory batches, and whenever current stock dips below that safety buffer, it flags a prominent Low Stock Alert and shows the exact deficit shortage so the chef can reorder immediately."*

- **Judge**: *"Why use Flask instead of Django or React?"*
  - **Your Answer**: *"Flask provides a lightweight micro-framework where every route, template, and model is explicit and transparent. It allows fast execution with zero unnecessary enterprise overhead, ideal for embedded kitchen tablets and local POS systems."*

---

## 9. Meal Planning, Verified Donations, and Waste Outcomes

The meal-management workflows extend the existing inventory application without replacing its current database tables or routes.

### Meal planning and actual results

- Open **Meal Planning** and create a plan for a date, meal slot, day type, and expected headcount.
- The server calculates `ceil(headcount * (1 + buffer / 100))`. A preview shows the calculation and any historical warnings before the plan is saved.
- Staff record prepared quantity, attendance, meals consumed, meals remaining, and actual demand once service is complete.
- Managers and administrators can change the approved preparation amount only with a reason. The original recommendation remains unchanged and both values are audited.

Historical warnings use completed plans with the same meal slot and day type and a headcount within 20% of the proposal. Each hint reports the supporting sample size; no recommendation changes a quantity automatically.

### Surplus, NGO pickup, and waste

- Donation batches are created only after consumption is recorded, the surplus meets the plan's saved threshold, and an authorized staff member confirms safety and holding conditions.
- The pickup deadline uses server UTC time. Statuses are checked on incoming application requests, and every acceptance/pickup action is checked again on the server. A browser countdown is informational only.
- An NGO account can accept an eligible batch. Staff must verify physical collection before it is counted as donated.
- Expired batches cannot be accepted or marked as donated. Staff may separately record expired, composted, internal-consumption, or safety-rejection outcomes. A collected donation cannot also be recorded as waste.
- Time limits do not establish food safety. Staff must follow applicable food-safety rules and check actual storage/holding conditions.

### Settings, users, and audit history

Managers can configure the buffer, maximum buffer, donation threshold, pickup and backup-alert windows, and minimum historical sample size. Existing plans retain snapshots of the settings used at creation.

Public registration is limited to staff and NGO accounts. An administrator can promote trusted users to mess manager from **User Access**. Manager overrides, user-role changes, settings changes, consumption records, donation transitions, and surplus outcomes appear in **Audit Logs**.

### Existing-database upgrade

Back up `instance/annapurna.db` before upgrading. Running `python run.py` calls SQLAlchemy `create_all()` to add the new meal-management tables without deleting existing data, then `app.migrations.upgrade_schema()` applies the additive `food_safety_confirmed` column upgrade if needed. No new Python packages are required; the existing `requirements.txt` remains sufficient.

The upgrade does not fabricate historical meal records. Historical recommendations become available after staff record enough actual meal results.

### Hackathon demonstration

1. Sign in as the seeded administrator and create or promote a trusted manager under **User Access**.
2. Register an NGO account separately, then sign back in as the manager.
3. Plan lunch for 100 people with a 5% buffer; review and save the 105-meal recommendation.
4. Record 105 meals prepared, 82 consumed, 23 remaining, and actual demand of 82.
5. Register 23 safe-to-donate meals (the default threshold is 15) and describe the holding condition.
6. Sign in as the NGO and accept the batch before the pickup deadline.
7. Sign in as staff or manager and confirm physical pickup.
8. Check the dashboard: the 23 meals count as donated only after pickup is confirmed.
9. Repeat with an expired batch to demonstrate that it cannot be accepted or counted as donated; record its actual waste/compost outcome separately.
10. Demonstrate a reasoned manager override, settings change, audit history, and historical warning after recording at least three comparable meals.

### Run tests

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The bundled Flask development server binds to `127.0.0.1` by default with debug mode off. Set `FLASK_DEBUG=true` only for local debugging; do not expose Flask's development server to the public internet.
