<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <img alt="KHO.CTRL" src="docs/assets/logo-light.svg" width="320">
  </picture>
</p>

# KHO.CTRL: Inventory Management System

English | [Tiếng Việt](README.vi.md)

A web app for warehouse management: track products, stock levels, suppliers, purchase and sales orders, and every stock movement. Built with Flask + PostgreSQL, with server-side rendered Jinja2 templates.

This project covers the **warehouse** only. The online store is a separate system and will connect through an API in phase 2.

The user interface is in Vietnamese.

## Status

Currently in **phase 1 (MVP)**.

| Area | Status |
|---|---|
| Staff login (email or username), two roles: `admin` / `staff` | ✅ Done |
| Admin account creation via `flask auth create-admin` | ✅ Done |
| UI: dashboard, login page, light/dark theme | ✅ Done |
| Remove sign-up and forgot-password forms from the login page (admins create accounts) | ✅ Done |
| Staff and accounts: add staff (creates the account), roles, lock, resign, password reset | ✅ Done |
| Activity log (admin only) | ✅ Done |
| Categories and products: search, filters, create, edit, discontinue, resale | ✅ Done |
| Warehouses, suppliers | ✅ Done |
| Purchase and sales orders: create, edit, approve, cancel, print | ✅ Done |
| Stock-in, stock-out and adjustment vouchers: approve, cancel, print; stock movements | ✅ Done |
| Reports (admin only): stock, low stock, stock movements, orders; filters by product, category and date | ✅ Done |
| API for the online store (phase 2) | ⏳ Not started |

Scope and roadmap (in Vietnamese): [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md).

## Tech stack

- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF (CSRF)
- **Database:** PostgreSQL
- **Frontend:** Jinja2, HTML, CSS, vanilla JavaScript (no React, no build step), Three.js for the 3D scene on the login page
- **Testing:** pytest, run on every pull request with GitHub Actions

## Getting started

Requirements: Python 3.10+, PostgreSQL, Git. Commands below are for Windows PowerShell.

### 1. Clone and install dependencies

```powershell
git clone https://github.com/ThanhLongLG/LGSTORE.git
cd LGSTORE
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create the database

In `psql` (or pgAdmin):

```sql
CREATE USER kho_user WITH PASSWORD 'your_password';
CREATE DATABASE inventory OWNER kho_user;
```

The user in `DATABASE_URL` **must own** the database, otherwise migrations fail with `permission denied for schema public`.

### 3. Create the `.env` file

```powershell
copy .env.example .env
```

Then edit `.env`:

| Variable | Purpose |
|---|---|
| `FLASK_APP` | Keep as `wsgi.py` |
| `SECRET_KEY` | Secret used to sign session cookies |
| `PASSWORD_PEPPER` | Secret mixed into passwords before hashing. **Required**: the app will not start without it |
| `DATABASE_URL` | e.g. `postgresql://kho_user:your_password@localhost:5432/inventory` |
| `TEST_DATABASE_URL` | Only needed for `pytest`. A separate database whose name must end with `_test`, because tests wipe it |

Generate random values for `SECRET_KEY` and `PASSWORD_PEPPER`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

> ⚠️ Set `PASSWORD_PEPPER` once and **never change it**. Changing it makes every stored password invalid.

### 4. Create tables and an admin account

```powershell
flask db upgrade
flask auth create-admin
```

`create-admin` prompts for a username, email, full name and password (at least 8 characters).

Optional, for development only: `flask seed-demo` adds 45 days of sample products, orders and vouchers. It keeps existing data, but there is no command to remove the sample data afterwards.

### 5. Run the app

```powershell
flask run --debug
```

Open http://127.0.0.1:5000/login and sign in with the email or username you just created.

## Common commands

```powershell
flask run --debug                    # run in development mode
flask routes                         # list routes
flask db migrate -m "message"        # generate a migration after changing models
flask db upgrade                     # apply migrations
flask auth create-admin              # create an admin account
pytest                               # run tests
```

Before running `pytest` for the first time, create the test database:

```sql
CREATE DATABASE inventory_test OWNER kho_user;
```

## Project structure

```
app/
├── __init__.py          # Create_app: builds the app, registers extensions and blueprints
├── config.py            # reads configuration from .env
├── extensions.py        # db, migrate, login_manager, csrf
├── modules/             # one folder (blueprint) per business module
│   ├── auth/            # login: models, routes, CLI commands
│   ├── users/           # staff and accounts
│   ├── activity/        # activity log
│   ├── categories/      # product categories
│   └── products/        # products
├── templates/           # Jinja2: base.html, index.html, login.html, partials/
└── static/              # css/, js/, fonts/
migrations/              # Alembic migrations (Flask-Migrate)
tests/                   # pytest tests
docs/                    # analysis and design documents (Vietnamese)
wsgi.py                  # entry point
```

To add a module, create a folder in `app/modules/` following the `auth` pattern, then register its blueprint inside `Create_app`. See [CLAUDE.md](CLAUDE.md) for architecture details.

## Key business rules

Full list (`BR-xx`, `NFR-xx`, in Vietnamese): [docs/02_USE_CASE.md](docs/02_USE_CASE.md).

- Prices use `Numeric(12, 2)`, never `Float`.
- Stock changes only when a stock-in, stock-out or adjustment slip is approved. Approval updates the quantity and records a stock movement in **the same transaction**.
- Stock can never go negative. Approved slips cannot be edited; mistakes are fixed with an adjustment slip.
- Accounts are never deleted; they are locked with `is_active_account = False`. Accounts of staff who have resigned cannot be unlocked.
- Emails are stored in lowercase.
- Every POST form must include a CSRF token.

## Documentation

Project documents are written in Vietnamese:

- [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md): goals, scope, phases, tech stack, cost
- [docs/02_USE_CASE.md](docs/02_USE_CASE.md): actors, use cases, business rules, non-functional requirements
- [docs/README.md](docs/README.md): index of design documents
- [CONTRIBUTING.md](CONTRIBUTING.md): commit and branch conventions

## Contributing

Work on a `feature/<name>` or `fix/<name>` branch, write commits following [Conventional Commits](https://www.conventionalcommits.org/) (e.g. `feat(auth): add login routes`), then open a pull request into `main`. See [CONTRIBUTING.md](CONTRIBUTING.md).
