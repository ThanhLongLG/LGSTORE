# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

KHO.CTRL: a warehouse management system (Flask + PostgreSQL, server-rendered Jinja2 UI). The UI, code comments and everything in `docs/` are written in **Vietnamese**; commit messages and PR descriptions are written in **English**.

Personal preferences go in `CLAUDE.local.md` (git-ignored), not in this file. `CLAUDE.vi.md` is a Vietnamese translation of this file for human readers; when you change one, update the other.

## Common commands

Run in Windows PowerShell, inside the `.venv` virtual environment:

```powershell
.venv\Scripts\activate
pip install -r requirements.txt

flask run --debug                      # run the app
flask routes                           # list routes

flask db migrate -m "description"      # generate a migration after changing a model
flask db upgrade                       # apply migrations to the database
flask auth create-admin                # create an admin account (asks for username, email, full name, password)
flask api create-key                   # create an API key for the online store (printed once)
flask seed-demo                        # add 45 days of sample data (development only; see app/seed.py)

pytest                                 # run all tests (needs TEST_DATABASE_URL)
pytest tests/test_auth.py              # run one file
pytest -k tc13                         # run one test by its TC code
```

Before the first run: copy `.env.example` to `.env` and create the PostgreSQL database. The user in `DATABASE_URL` must own the database, otherwise `flask db upgrade` fails with `permission denied for schema public`. `PASSWORD_PEPPER` in `.env` is required (the app does not start without it) and must not change once users exist. To run `pytest`, create a separate database and set it in `TEST_DATABASE_URL`; its name must end in `_test` because the tests wipe it.

## Documentation

- `docs/PROJECT_OVERVIEW.md`: goals, scope, tech stack and phases, written as GĐ1–GĐ3 in the docs (phase 1: core; phase 2: online store integration; phase 3: extensions).
- `docs/02_USE_CASE.md`: actors, use cases (`UC-xx.y`), business rules (`BR-xx`) and non-functional requirements (`NFR-xx`), each with a phase column (GĐ). **Only implement phase 1 items** unless the user asks otherwise.
- `docs/03_CLASS_DIAGRAM.md`: phase 1 class diagram. `docs/04_DATABASE_ERD.md` and its source `docs/erd.dbml`: tables, columns and PostgreSQL constraints; **the source of truth for models and migrations** (edit `erd.dbml` first, then update the document).
- Role mapping: Manager in the docs = `admin` in code; Staff = `staff`.
- An employee and their account are the same row in `users` (there is no separate employee table). UC-07 covers the profile (adding an employee also creates the account; a resignation sets `resigned_at` and locks the account, which can never be reopened, BR-17). UC-08 covers roles, lock/unlock and password resets. The `User` model already has `phone`, `must_change_password`, `resigned_at` and 2 `CHECK` constraints (`ck_users_role`, `ck_users_resigned_locked`).
- Phase 1 has 3 kinds of stock voucher: receipt (linked to an approved purchase order if there is one), issue (for a sales order) and adjustment (UC-01.11; only a Manager can create and edit it, BR-27). To correct an approved voucher, create an adjustment voucher; never edit the old one.
- Phase 1 does not store expiry dates; they are tracked per batch in phase 3. Do not add an expiry column to `products`.

## Architecture

**App factory:** the factory function is `Create_app` (capital C) in `app/__init__.py`, called by `wsgi.py`. Extensions (`db`, `migrate`, `login_manager`, `csrf`) are declared in `app/extensions.py` to avoid circular imports; models and routes always import `db` from there.

**Business modules:** each module is a folder in `app/modules/`, following the `auth` pattern:
- `__init__.py` creates the `<name>_bp` blueprint, then imports `models, routes` at the **end of the file**. Without that import, Flask-Migrate does not see the models and the routes return 404.
- Blueprints are imported and registered **inside** `Create_app`, not at the top of `app/__init__.py`.
- `auth_bp` deliberately has no `url_prefix`: the path is `/login`, while the endpoint is `auth.login`.
- Modules with many rules are split like `users`: `routes.py` handles requests and calls `commit`; `services.py` checks the rules and changes data, never commits, and raises `BusinessError` (`app/errors.py`) when a rule is broken; `forms.py` reads and validates forms.

**Existing modules:** `auth` (login, `User` model), `users` (`/users`: UC-07 and UC-08; reuses the `User` model, so it has no `models.py`), `activity` (`/activity-logs`: activity log, read-only, BR-21), `categories` (`/categories`: UC-02.7, admin only), `products` (`/products`: UC-02; everyone can view, admins can add, edit, discontinue, resume selling and delete), `suppliers` (`/suppliers`: UC-06, admin only; the tax code is normalized and must be unique, BR-15; a supplier with unfinished orders cannot be stopped, BR-16; stopped suppliers can be resumed, BR-29), `warehouses` (`/warehouses`: UC-09.1 and UC-09.3, admin only; also holds the `Stock` model, and `total_stock` and `lock_stocks` in `services.py`), `orders` (`/orders`: UC-03; purchase and sales orders share one table, told apart by `type`; everyone can view, create, edit and print, admins can approve and cancel; only pending orders can be edited, BR-09; orders with pending vouchers cannot be cancelled, BR-10), `documents` (`/documents`: UC-01; the three kinds of voucher share one table, told apart by `type`; everyone can view, create and edit import and export vouchers, admins can approve and cancel; an export voucher is created from a sales order and copies its lines, so only its note can be edited, BR-24; only admins can create and edit adjustment vouchers, whose lines have a signed quantity and a reason but no price, BR-27: check `StockDocument.editable_by(user)` before showing an edit link or saving an edit), `stock_movements` (`/stock-movements`: UC-01.10, read-only, BR-26; the `StockMovement` model is in `documents/models.py`; `?product=<id>` shows one product's stock card), `reports` (`/reports`: UC-05, admin only, read-only; tabs for stock, low stock, stock movements and orders; it has no `models.py`, and its queries are in `services.py`), `dashboard` (the `/` page; only `services.py`, because the `home` route is in `Create_app`; everyone can view), `api` (`/api/v1`: phase 2, JSON for the online store; no login, every request needs an API key).

**Authorization:** admin-only routes must have `@admin_required` (`auth/decorators.py`), placed **directly below** the `@..._bp.route` line; it has no effect above it. Hiding a sidebar link does not replace the server-side check (NFR-02).

**Activity log:** important actions call `log_action(...)` (`activity/services.py`) before the route calls `commit`. The function does not commit by itself, so the action and its log entry are saved or rolled back together (NFR-03). When adding an action code, add its Vietnamese label to `ACTIONS`. Never log passwords.

**State-changing actions:** follow `run_action` in `products/routes.py`: lock the row with `get_for_update`, call the function in `services.py`, `commit`, and only then `flash` success; on `BusinessError`, `rollback` and `flash` the error.

**Error pages:** `register_error_pages` (`app/errors.py`) handles 404, 405, expired forms (`CSRFError`, 400) and 500 with the standalone `errors/error.html`; 403 has its own page. Their titles are in English on purpose. The 500 handler shows a 6-character code and logs the same code with the method, path and user id, so search the terminal output for the code a user reports. It must not touch the database, which may be what failed: it renders with `app.jinja_env.get_template(...)`, because `render_template` runs the `stock_alerts` context processor, and it reads the user id from `session` instead of `current_user`. `flask run --debug` shows the debugger instead of the 500 page.

**API (phase 2):** `require_key` in `api/routes.py` runs before every route of `api_bp` and returns 401 unless the `X-API-Key` header holds an active key. Keep it on `before_request`, not `before_app_request`, which would lock the whole site. Create keys with `flask api create-key`: the key is printed once and only its SHA-256 hash is stored, so always go through `hash_key` (`api/services.py`). Revoke a key with `is_active = False`. Errors must be JSON (`jsonify(error=...), <status>`), not `abort()`, which returns an HTML page.

**Security headers (NFR-08):** `register_security_headers` (`app/security.py`) adds them to every response through `after_request`, which also runs for the 500 page, so it must not touch the database. The CSP blocks inline scripts: put JavaScript in `static/js/` and never use `<script>` with code inside or attributes such as `onclick` (TC-198 checks the templates). Inline `style="..."` is allowed. Loading anything from another domain requires adding it to `CSP`. Keep `Referrer-Policy` at `same-origin`: with `no-referrer`, Flask-WTF rejects every POST form over HTTPS. The `session` and `remember_token` cookies are both `SameSite=Lax`. HSTS and `Secure` cookies are not set yet because they need HTTPS.

**Money and product codes:** display prices with the `|money` filter and read them from forms with `parse_money` (`app/formatting.py`; accepts `25000` or `25.000`, rejects `25.50`). Product codes are always converted to uppercase before the duplicate check and before saving (BR-05).

**List pages:** filter and paginate through URL parameters (`db.paginate`), following `users/index.html`; reuse `partials/pagination.html` and `css/list.css`. Accent-insensitive search uses `matches()` in `app/search.py` (built on PostgreSQL's `translate()`). Pages that show data from related tables use `joinedload` to avoid N+1 queries.

**Reports:** functions in `reports/services.py` return an unexecuted `select`, so the route can add filters and pagination. Each row has several columns, so paginate with `RowPagination` (`app/pagination.py`), because `db.paginate` keeps only the first column; load related tables with `selectinload`, because `joinedload` breaks a query that uses `GROUP BY`. Stock figures come only from `stocks` and `stock_movements`, which change only when a voucher is approved (BR-13). Date ranges come from `read_period` and include both days, so compare with `< end + timedelta(days=1)`. Day boundaries follow the time zone of the PostgreSQL session, which must be UTC+7. The order report counts orders by creation date and leaves cancelled orders out of the totals.

**Printing:** pages that can be printed load `css/print.css` with `media="print"` and have a button with the `data-print` attribute (handled in `base.js`). Add the `no-print` class to anything inside the page content that must not be printed. The signature block on vouchers (`.signatures`) is the opposite: hidden on screen by `order.css`, shown by `print.css`.

**Warehouses and stock:** phase 1 has a single warehouse, `WH-01`, created by the migration; its code cannot be edited and there is no add or delete page. A product that has never been received has no row in `stocks`, so always read its total through `total_stock` (returns 0 in that case).

**Approving vouchers:** `approve` in `documents/services.py` is the only code that changes stock, through `apply_to_stock`, which updates `stocks` and writes `stock_movements`. Rows are always locked in the same order to avoid deadlocks: voucher, order, then stock rows by `product_id` (`lock_stocks` also creates missing rows). Approval locks the order with `FOR UPDATE`; creating or editing an import voucher only needs `FOR SHARE` (`lock_order_to_receive`), but creating an export voucher needs `FOR UPDATE`, because a sales order can have only one pending export voucher at a time. Approving an export voucher rechecks the order with `require_can_ship` and sets it to `shipped`. `remaining_quantities` counts approved vouchers only, so call `check_remaining` before changing the voucher's status and `update_received_status` after it.

**Circular imports:** `orders`, `products` and `documents` import each other. In `documents/services.py`, keep `from app.modules.orders import services as order_services` and use its functions at run time instead of importing them by name.

**CSRF is enabled globally:** every POST form must include `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`, otherwise it fails with a 400 error.

**Login:** the `identity` field accepts an email (matched in lowercase) or a username, so emails must be stored in lowercase. Passwords are combined with `PASSWORD_PEPPER` using HMAC-SHA256 before hashing (scrypt), so always go through `User.set_password` / `check_password` and never call `generate_password_hash` directly. After login the user returns to `?next=`, but only if `is_safe_next` accepts it (blocks open redirects); use the same check for any redirect target that comes from a request. `go_to_login` (the `unauthorized_handler`) sets `next` for GET requests only, because returning to a POST-only URL gives a 405. There are 2 roles: `admin` and `staff`. Lock accounts with `is_active_account = False` instead of deleting them (BR-18). While `must_change_password` is set, the `require_password_change` hook (`before_app_request` in `auth/routes.py`) redirects every page to `/change-password` (BR-20); new routes in other modules need nothing extra, but an endpoint that must stay reachable in that state has to be added to `ALLOWED_WHILE_MUST_CHANGE`.

**Sidebar:** for admin-only links, add `'admin': true` in `partials/sidebar.html` (same for the shortcut tiles in `index.html`); for pages with a `?q=` search box, add `'search': true`.

**Templates:** in-app pages extend `base.html` (sidebar, topbar, footer; the shared `<head>` content is in `partials/head.html`) and pass `active_page` to highlight the sidebar item (the `key` values are in `partials/sidebar.html`). `login.html` is a standalone page: it does not extend `base.html` but shares `head.html`, `brand.html` and `theme_toggle.html`. The topbar reads `current_user`; logout is a POST form with a CSRF token. Every template gets `stock_alerts` (low-stock products for the topbar bell) from a context processor in `Create_app`, which adds one query to each page for logged-in users.

**CSS/JS:** plain JavaScript, no React, no build step. Shared design tokens and components are in `css/base.css`; media queries live in each page's own CSS. Fonts are self-hosted in `static/fonts/` (the preload paths in `head.html` must match `@font-face` in `base.css` exactly). The login page uses Three.js (`login3d.js` imports `three.module.min.js`). `base.js` must load synchronously in `<head>` to prevent a theme color flash. `url_for('static', ...)` automatically adds `?v=<mtime>` (set up in `Create_app`) because static files are cached for 1 year.

## Tests

- Tests run on PostgreSQL, not SQLite, because the code needs `translate()` and `SELECT ... FOR UPDATE`. `conftest.py` stops immediately if the database name does not end in `_test`. Tables are created with `db.create_all()`, so the tests do **not** check migration files; CI does.
- CI (`.github/workflows/tests.yml`) runs on every PR and on pushes to `main`: `flask db upgrade` on an empty database, `flask db check` (fails when a model changed without a migration), then `pytest`. `main` only accepts PRs whose `test` check is green; that name is the job name, so renaming the job means updating the `main` ruleset on GitHub. The repository is public: put only throwaway values in the workflow, never anything from `.env`. `TZ` and `PGTZ` must stay the same (UTC+7), or date-based tests can fail.
- `TestConfig` (`app/config.py`) disables CSRF, so tests cannot catch a form that is missing `csrf_token`; check that in a browser.
- Shared fixtures in `tests/conftest.py`: `client`, `make_user`, `login`, `admin_client`, `staff_client`, `get_user`, `make_category`, `make_product`, `make_supplier`, `make_warehouse` (tests do not run migrations, so `WH-01` does not exist until created), `make_stock`, `make_order`, `make_document` (writes the voucher directly, so an `approved` one does **not** change stock), `make_movement` (writes a stock movement and its approved voucher, also without changing stock), `count_queries` (counts SQL queries, to catch N+1). Data is wiped after each test.
- Function names: `test_tcXX_<English description>`. TC-01 to TC-206 are taken; number new tests from TC-207. For admin-only GET pages, add the path to `ADMIN_PAGES` (`tests/test_auth.py`).
- After writing a test, break the code on purpose to confirm the test fails, then restore the code.

## Not finished yet

- `docs/README.md` lists files `01_` to `12_`, but most do not exist yet; the current ones are `PROJECT_OVERVIEW.md`, `02_USE_CASE.md`, `03_CLASS_DIAGRAM.md` and `04_DATABASE_ERD.md`.

## Business rules

The full list is in `docs/02_USE_CASE.md` (BR and NFR sections). When implementing a rule, put its code in a comment, for example `# BR-02: Không xuất quá tồn kho`; name the matching test with its `TC-xx` code.

Rules to always keep in mind:
- Money uses `Numeric(12, 2)`, never `Float` (NFR-07).
- Stock changes only when a voucher is approved (BR-03). On approval, update the quantity and write the stock movement in the same transaction (NFR-05, BR-26).
- Stock can never go negative (BR-02): lock the stock rows with `SELECT ... FOR UPDATE` when approving **any kind of voucher** (not only issues), so that `balance_after` in the stock movement is correct (NFR-05).
- Approving a voucher linked to an order: check again that the order is still valid inside the approval transaction. Cancelling an order: block it while vouchers are pending approval, and show their codes (BR-10).
- A sales issue voucher ships the full quantity on the order; each sales order can have only one approved issue voucher (BR-24).
- Admins cannot lock or demote themselves; at least one active admin must always remain (BR-19).
- This project covers only the warehouse; the online store is a separate system, connected through an API in phase 2.

## Git conventions

Details are in `CONTRIBUTING.md`. Use Conventional Commits with the module name as `scope`, for example `feat(auth): add login routes`; the first line is at most 72 characters, in the imperative mood, with no trailing period. Work on a `feature/<name>` or `fix/<name>` branch, then open a PR into `main`.

PR descriptions use the Summary / Changes / Notes template; PRs with code also include How to test and Screenshots.
- **Summary**: 1–2 sentences; reading this alone should be enough to understand the PR.
- **Changes**: bullet points, each starting with a verb (Add, Update, Fix, Remove), like commit messages.
- **Notes**: what reviewers need to know, such as missing parts, temporarily broken links, or anything that has to be re-run.
