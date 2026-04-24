"""
Budget Planner — Flask application.

Run with:
    python app.py

Then open http://127.0.0.1:5000 in your browser.
"""
# Standard library imports
from datetime import datetime, date
# Flask core: the application factory, template rendering, redirects,
# URL building, request parsing, JSON responses, and flash messages.
from flask import Flask, render_template, redirect, url_for, request, jsonify, flash
# Flask-SQLAlchemy provides the ORM layer that maps Python classes to
# database tables, so we never write raw SQL in this file.
from flask_sqlalchemy import SQLAlchemy
# Flask-Login manages user sessions: tracking who is logged in,
# protecting routes that require authentication, and providing the
# current_user proxy that gives access to the logged-in user's data.
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user, login_required, current_user
)
# Werkzeug security utilities for password hashing and verification
from werkzeug.security import generate_password_hash, check_password_hash
import os

# ---------------------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)

# SECRET_KEY is used by Flask to sign session cookies. In production this
# must be set as a real secret via an environment variable; the fallback
# string here is only safe for local development.
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-me-in-production-please')
# SQLite database stored in the instance/ folder next to this file.
# SQLAlchemy creates the file automatically if it does not exist.
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///budget.db'
# Disables a Flask-SQLAlchemy feature that tracks every object modification
# and signals events. Turning it off saves memory and suppresses a warning.
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# Initialise the database extension with the app instance.
db = SQLAlchemy(app)
# Initialise Flask-Login and tell it which route to redirect unauthenticated
# users to when they try to access a @login_required page.
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# ---------------------------------------------------------------------------
# Database models
# ---------------------------------------------------------------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    currency_symbol = db.Column(db.String(5), default='€')
    savings = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
# One-to-many relationships. cascade='all, delete-orphan' means that
    # deleting a User automatically deletes all their related rows too,
    # keeping the database clean without manual cleanup.

    categories = db.relationship('Category', backref='user', lazy=True, cascade='all, delete-orphan')
    transactions = db.relationship('Transaction', backref='user', lazy=True, cascade='all, delete-orphan')
    gifts = db.relationship('Gift', backref='user', lazy=True, cascade='all, delete-orphan')
    gift_expenses = db.relationship('GiftExpense', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        # Use pbkdf2:sha256 explicitly — Werkzeug's default (scrypt) requires
        # an OpenSSL build that's not always present on macOS Python 3.9.
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256')

    def check_password(self, password):
                # check_password_hash runs the same hashing algorithm on the
        # submitted password and compares it to the stored hash.
        # Returns True if they match, False otherwise.

        return check_password_hash(self.password_hash, password)

#a named spending category with a monthly budget allocation. Each category belongs to one user and can have many transactions
class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    budget = db.Column(db.Float, default=0.0)

    transactions = db.relationship('Transaction', backref='category', lazy=True, cascade='all, delete-orphan')

#A single expense logged against a category.
#Linked to both the user (for ownership checks) and the category
#(for spending aggregation).
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))
    date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

#A sum of money received as a gift.
#Tracked separately from the living budget so it does not
#distort spending categories.
class Gift(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))
    date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

#Money spent FROM gifted funds (reduces gifted balance).
class GiftExpense(db.Model):
    """Money spent FROM gifted funds (reduces gifted balance)."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))
    date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    #Flask-Login calls this function on every request to reload the
    #logged-in user from the session. It receives the user ID stored
    #in the session cookie and must return the matching User object,
    #or None if the ID is not found.

    return db.session.get(User, int(user_id))


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------
@app.route('/')
def index():
    #Root route: redirects authenticated users straight to the dashboard,
    #and unauthenticated users to the login page.
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    #GET:  Render the login form.
    #POST: Read the submitted username and password, look up the user,
    #verify the password hash, and redirect to the dashboard on
    #success or flash an error on failure.
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user, remember=True)
            return redirect(url_for('dashboard'))
        flash('Invalid username or password.', 'error')

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
     # Already logged in: no need to register again.
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        # Server-side validation: the frontend enforces these too, but
        # server-side checks are necessary in case the form is submitted
        # directly (e.g. via curl or a modified browser request).
        if not username or not password:
            flash('Username and password are required.', 'error')
            return render_template('register.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('register.html')
        if User.query.filter_by(username=username).first():
             # Username must be unique; the database also enforces this,
            # but checking here lets us show a friendlier error message.
            flash('Username already taken.', 'error')
            return render_template('register.html')
        # Create the user and hash the password before saving.

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        # Seed a few default categories so the dashboard isn't empty
        defaults = [
            ('Food', 100), ('Clubbing', 100), ('Beauty', 100),
            ('Travel', 100), ('Gym', 50), ('Random', 100),
        ]
        for name, budget in defaults:
            db.session.add(Category(user_id=user.id, name=name, budget=budget))
        db.session.commit()

        # Log the new user in immediately so they land on the dashboard
        # without having to sign in again straight after registering.

        login_user(user)
        return redirect(url_for('dashboard'))

    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    #Clears the user's session and redirects to the login page.
    logout_user()
    return redirect(url_for('login'))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.route('/dashboard')
@login_required
def dashboard():
    #Renders the dashboard shell. All data is loaded dynamically by
    #dashboard.js via the /api/summary endpoint, so this route only
    #needs to pass the current user object to the template for the
    #username display in the topbar.
    return render_template('dashboard.html', user=current_user)


# ---------------------------------------------------------------------------
# JSON API — used by the dashboard JS
# ---------------------------------------------------------------------------
@app.route('/api/summary')
@login_required
def api_summary():
    """Return everything the dashboard needs in one payload."""
    # --- Living budget: per-category actual spending ---
    # For each category, sum all its transaction amounts in Python.
    # This is equivalent to a SQL GROUP BY but done via the ORM
    # relationships already loaded on current_user.
    cats = []
    total_budget = 0.0
    total_actual = 0.0
    for c in current_user.categories:
        actual = sum(t.amount for t in c.transactions)
        total_budget += c.budget
        total_actual += actual
        cats.append({
            'id': c.id,
            'name': c.name,
            'budget': round(c.budget, 2),
            'actual': round(actual, 2),
            # Positive = under budget (money remaining), negative = over budget.
            'difference': round(c.budget - actual, 2),
        })

    # --- Gift ledger: sort each list by date descending ---
    gifts = sorted(current_user.gifts, key=lambda g: g.date, reverse=True)
    gifts_received = sum(g.amount for g in gifts)
    gift_expenses = sorted(current_user.gift_expenses, key=lambda e: e.date, reverse=True)
    gifts_spent = sum(e.amount for e in gift_expenses)
    gifted_total = gifts_received - gifts_spent
    living_remaining = total_budget - total_actual

    # Combined ledger of gift activity (deposits + spending), most recent first
    gift_ledger = []
    for g in gifts:
        gift_ledger.append({
            'id': g.id, 'kind': 'gift',
            'amount': round(g.amount, 2),
            'description': g.description or '',
            'date': g.date.isoformat() if g.date else '',
        })
    for e in gift_expenses:
        gift_ledger.append({
            'id': e.id, 'kind': 'expense',
            'amount': round(e.amount, 2),
            'description': e.description or '',
            'date': e.date.isoformat() if e.date else '',
        })
            # Re-sort the merged list so gifts and expenses interleave chronologically.
    gift_ledger.sort(key=lambda x: x['date'], reverse=True)
    # --- Transactions: flatten all categories into one list ---
    # The frontend shows the 20 most recent transactions in the activity feed.
    transactions = []
    for c in current_user.categories:
        for t in c.transactions:
            transactions.append({
                'id': t.id,
                'category_id': c.id,
                'category': c.name,
                'amount': round(t.amount, 2),
                'description': t.description or '',
                'date': t.date.isoformat() if t.date else '',
            })
    transactions.sort(key=lambda x: x['date'], reverse=True)

    # Return the complete payload. round() is applied to every float to
    # avoid floating-point noise (e.g. 99.99999999) in the UI.
    return jsonify({
        'currency': current_user.currency_symbol,
        'username': current_user.username,
        'savings': round(current_user.savings, 2),
        'living_budget_total': round(total_budget, 2),
        'living_actual_total': round(total_actual, 2),
        'living_remaining': round(living_remaining, 2),
        'gifts_received': round(gifts_received, 2),
        'gifts_spent': round(gifts_spent, 2),
        'gifted_total': round(gifted_total, 2),
        'total_money': round(living_remaining + gifted_total + current_user.savings, 2),
        'categories': cats,
        'gifts': [
            {'id': g.id, 'amount': round(g.amount, 2), 'description': g.description or '', 'date': g.date.isoformat() if g.date else ''}
            for g in gifts
        ],
        'gift_expenses': [
            {'id': e.id, 'amount': round(e.amount, 2), 'description': e.description or '', 'date': e.date.isoformat() if e.date else ''}
            for e in gift_expenses
        ],
        'gift_ledger': gift_ledger,
        'transactions': transactions[:20],  # most recent 20
    })


# --- Currency ----------------------------------------------------------------
@app.route('/api/currency', methods=['POST'])
@login_required
def api_currency():
    #Updates the user's preferred currency symbol.
    #Strips whitespace and limits to 5 characters to match the column size.
    data = request.get_json(silent=True) or {}
    symbol = (data.get('symbol') or '').strip()[:5]
    if symbol:
        current_user.currency_symbol = symbol
        db.session.commit()
    return jsonify({'ok': True, 'currency': current_user.currency_symbol})


# --- Savings -----------------------------------------------------------------
@app.route('/api/savings', methods=['POST'])
@login_required
def api_savings():
    #Overwrites the user's savings figure with the submitted amount.
    #Returns a 400 error if the value cannot be converted to a float.
    data = request.get_json(silent=True) or {}
    try:
        current_user.savings = float(data.get('amount', 0))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'Invalid amount'}), 400
    db.session.commit()
    return jsonify({'ok': True, 'savings': current_user.savings})


# --- Categories --------------------------------------------------------------
@app.route('/api/categories', methods=['POST'])
@login_required
def api_add_category():
    #Creates a new budget category for the current user.
    #Validates that a non-empty name and a numeric budget are provided.
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    try:
        budget = float(data.get('budget', 0))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'Invalid budget'}), 400
    if not name:
        return jsonify({'ok': False, 'error': 'Name required'}), 400
    cat = Category(user_id=current_user.id, name=name, budget=budget)
    db.session.add(cat)
    db.session.commit()
    return jsonify({'ok': True, 'id': cat.id})


@app.route('/api/categories/<int:cid>', methods=['PUT', 'DELETE'])
@login_required
def api_edit_category(cid):
    #PUT:    Update a category's name and/or budget.
    #DELETE: Remove the category and all its transactions (cascade handled
    #by the ORM relationship defined on the Category model).
    cat = Category.query.filter_by(id=cid, user_id=current_user.id).first_or_404()
    if request.method == 'DELETE':
        db.session.delete(cat)
        db.session.commit()
        return jsonify({'ok': True})

    data = request.get_json(silent=True) or {}
    if 'name' in data:
         # Fall back to the existing name if the submitted value is empty.
        cat.name = (data['name'] or '').strip() or cat.name
    if 'budget' in data:
        try:
            cat.budget = float(data['budget'])
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': 'Invalid budget'}), 400
    db.session.commit()
    return jsonify({'ok': True})


# --- Transactions ------------------------------------------------------------
@app.route('/api/transactions', methods=['POST'])
@login_required
def api_add_transaction():
    #Logs a new expense transaction against a category.
    #Validates category ownership so a user cannot log transactions
    #against another user's categories by forging the category_id.
    #Falls back to today's date if none is provided or if parsing fails.
    data = request.get_json(silent=True) or {}
    try:
        cid = int(data.get('category_id'))
        amount = float(data.get('amount'))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'Invalid input'}), 400
    # Ownership check: the category must belong to the current user.
    cat = Category.query.filter_by(id=cid, user_id=current_user.id).first()
    if not cat:
        return jsonify({'ok': False, 'error': 'Unknown category'}), 400
    description = (data.get('description') or '').strip()
    txn_date = date.today()
    if data.get('date'):
        try:
            txn_date = datetime.strptime(data['date'], '%Y-%m-%d').date()
        except ValueError:
            pass # silently fall back to today if the date string is malformed
    txn = Transaction(
        user_id=current_user.id,
        category_id=cid,
        amount=amount,
        description=description,
        date=txn_date,
    )
    db.session.add(txn)
    db.session.commit()
    return jsonify({'ok': True, 'id': txn.id})


@app.route('/api/transactions/<int:tid>', methods=['DELETE'])
@login_required
def api_delete_transaction(tid):
    #Deletes a single transaction by ID.
    #The user_id filter prevents deleting another user's transactions.
    txn = Transaction.query.filter_by(id=tid, user_id=current_user.id).first_or_404()
    db.session.delete(txn)
    db.session.commit()
    return jsonify({'ok': True})


# --- Gifts -------------------------------------------------------------------
@app.route('/api/gifts', methods=['POST'])
@login_required
def api_add_gift():
    #Records a new incoming gift.
    #Date parsing follows the same fallback pattern as transactions:
    #if the submitted date string is missing or malformed, today is used.
    data = request.get_json(silent=True) or {}
    try:
        amount = float(data.get('amount'))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'Invalid amount'}), 400
    description = (data.get('description') or '').strip()
    gift_date = date.today()
    if data.get('date'):
        try:
            gift_date = datetime.strptime(data['date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    gift = Gift(user_id=current_user.id, amount=amount, description=description, date=gift_date)
    db.session.add(gift)
    db.session.commit()
    return jsonify({'ok': True, 'id': gift.id})


@app.route('/api/gifts/<int:gid>', methods=['DELETE'])
@login_required
def api_delete_gift(gid):
    #Deletes a gift entry. Ownership verified via user_id filter.
    gift = Gift.query.filter_by(id=gid, user_id=current_user.id).first_or_404()
    db.session.delete(gift)
    db.session.commit()
    return jsonify({'ok': True})


# --- Gift expenses (spending FROM gifted money) -----------------------------
@app.route('/api/gift-expenses', methods=['POST'])
@login_required
def api_add_gift_expense():
    #Records spending drawn from the gifted money pool.
    data = request.get_json(silent=True) or {}
    try:
        amount = float(data.get('amount'))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'Invalid amount'}), 400
    if amount <= 0:
        return jsonify({'ok': False, 'error': 'Amount must be positive'}), 400
    description = (data.get('description') or '').strip()
    exp_date = date.today()
    if data.get('date'):
        try:
            exp_date = datetime.strptime(data['date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    exp = GiftExpense(
        user_id=current_user.id,
        amount=amount,
        description=description,
        date=exp_date,
    )
    db.session.add(exp)
    db.session.commit()
    return jsonify({'ok': True, 'id': exp.id})


@app.route('/api/gift-expenses/<int:eid>', methods=['DELETE'])
@login_required
def api_delete_gift_expense(eid):
    #Deletes a gift expense entry. Ownership verified via user_id filter.
    exp = GiftExpense.query.filter_by(id=eid, user_id=current_user.id).first_or_404()
    db.session.delete(exp)
    db.session.commit()
    return jsonify({'ok': True})


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------
def init_db():
    # Creates all database tables defined by the models above if they do
    #not already exist. Safe to call repeatedly; it will not drop or
    #overwrite existing tables.
    #app_context() is required because SQLAlchemy needs the Flask app
    #context to know which database URI to connect to.
    with app.app_context():
        db.create_all()


if __name__ == '__main__':
    # Initialise the database before starting the server.
    init_db()
        # debug=True enables the interactive debugger and auto-reloads the
    # server whenever a Python file changes. Never use debug=True in production.
    app.run(debug=True, host='127.0.0.1', port=5000)