# rebates-app
Rebate management web app – VH5034 uni project

## About
<!-- Write a short description of the app in your own words here. -->

## Live site
https://rebates-app-taine.onrender.com

The free hosting plan sleeps after about 15 minutes without visitors, so the first
page can take up to a minute to load.

### Demo logins
| Role | Email | Password |
|---|---|---|
| Admin | `demo_admin@example.com` | *(see submission notes)* |
| Admin | `sam_admin@example.com` | *(see submission notes)* |
| Regular | `demo_regular@example.com` | *(see submission notes)* |

Running locally, the demo password is `DemoPass123!`.

## Features
- Register, log in, and log out with confirmation
- Two login types: **Admin** (create, read, update, delete) and **Regular** (create, read, update)
- Rebates with items, sent to an admin approver, approved or declined with a reason
- Editing a rebate that isn't approved sends it back for approval
- Approval history and activity log on every rebate
- Pages to browse every table, with add, edit and (admin-only) soft delete
- Validation with clear error messages, and success messages after every action
- Audit log of every change; errors and blocked actions written to the server log

## Tech stack
- Python 3.13+, Django 6
- SQLite (local) / PostgreSQL (Render)
- HTML templates with Bootstrap 5
- Gunicorn and WhiteNoise on Render

## Running locally
```bash
git clone https://github.com/Redgard-Taine/rebates-app.git
cd rebates-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # asks for email, first name, last name, password
python manage.py seed              # fills every table with test data
python manage.py runserver
```
Then open http://127.0.0.1:8000

## Running the tests
```bash
python manage.py test rebates
```

## Code quality checks
```bash
pip install black flake8
black .     # formats the code
flake8      # checks for problems
```

## Project structure
| File | Purpose |
|---|---|
| `rebates/models.py` | Database tables (matches the ERD) |
| `rebates/services.py` | Workflow rules: submit, approve, decline, soft delete, audit logging |
| `rebates/views.py` | Rebate pages, registration and logout |
| `rebates/table_views.py` | Generic list/view/add/edit/delete pages used by every other table |
| `rebates/tables.py` | Settings and rules for each table |
| `rebates/forms.py` | Forms and validation |
| `rebates/tests.py` | Automated tests |
| `rebates/management/commands/seed.py` | Test data (10+ records per table) |
| `docs/` | ERD and `schema.sql` |
