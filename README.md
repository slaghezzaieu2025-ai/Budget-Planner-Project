# Ledger — a personal budget planner

A Flask-based budget planner inspired by the screenshot you shared, redesigned with a calmer, editorial aesthetic. Tracks daily expenses across categories, gifted money, and savings, all behind a login.

## What's included

- **Login + register** (passwords are hashed with Werkzeug; sessions via Flask-Login)
- **Total balance** prominently displayed (= living budget remaining + gifts + savings)
- **Living budget** with editable categories, donut chart (Where it went), and bar chart (Budget vs Actual)
- **Daily transactions** logged against any category
- **Gifted money** log
- **Savings** field
- Currency symbol picker (€, $, £, ¥, ₹, ₣, kr)
- SQLite database that auto-creates on first run

## Setup (VS Code on macOS / Linux / Windows)

1. **Open the project folder in VS Code.**
   `File → Open Folder…` and choose this `budget_planner/` directory.

2. **Open a terminal** inside VS Code: `Terminal → New Terminal`.

3. **Create a virtual environment and activate it**

   macOS / Linux:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

   Windows (PowerShell):
   ```powershell
   python -m venv venv
   venv\Scripts\Activate.ps1
   ```

4. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run the app**
   ```bash
   python app.py
   ```

6. **Open** [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.
   On first visit you'll be sent to the login page — click **Create an account** to register. New accounts are seeded with a few default categories (Food, Clubbing, Beauty, Travel, Gym, Random) so the dashboard isn't empty. Edit them, delete them, or add your own.

## Project structure

```
budget_planner/
├── app.py                  # Flask app + models + JSON API
├── requirements.txt
├── README.md
├── instance/
│   └── budget.db           # SQLite database (auto-created)
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   └── dashboard.html
└── static/
    ├── css/style.css
    └── js/dashboard.js
```

## How the math works

- **Living budget remaining** = sum of (category budget − category actual spent)
- **Gifted total** = sum of all gifts you've logged
- **Total money** = living budget remaining + gifted total + savings

## Customization tips

- **Change the seed categories**: edit the `defaults` list in `register()` inside `app.py`.
- **Change the color palette**: edit the `PALETTE` array at the top of `static/js/dashboard.js`, or the CSS variables at the top of `static/css/style.css`.
- **Change the secret key** before deploying: set the `SECRET_KEY` environment variable, or edit `app.config['SECRET_KEY']` in `app.py`.

## Production note

This app is set to `debug=True` for local development. **Don't run it as-is on a public server.** For production, use a proper WSGI server (gunicorn, uWSGI), a real secret key, and HTTPS.