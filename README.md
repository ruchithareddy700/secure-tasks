# SecureTasks : Secure Task Manager

## Project Title and Overview

**SecureTasks** is a python/flask based multi user task management system. Users can perform CRUD on their own tasks while an admin (separately created) can moderate tasks and users.

This is mainly a security oriented application where each action is logged, rate limited, authorised, authenticated and validated and responses don't give away information about the application. It is a four layer monolith (jinja2 templates, flask routes/forms, sqlalchemy models, sqlite database) which has security implemented on all four layers.

**Stack:** Python 3.13, Flask 3.1, SQLAlchemy 2.1, SQLite, Flask-WTF, Flask-Login, Flask-Bcrypt, Flask-Limiter, Flask-Talisman.

## Features and Security Objectives

**Features**

- Login/Logout/Register with server side checks
- Create/List/Edit/Delete tasks from client side
- User types : `user` (can see his own tasks) and `admin` (can see/delete all users/tasks)
- Admin is created offline through script, registration on web site can only create regular user
- Prevent admin deleting himself and delete tasks when user is deleted
- Error pages for 400, 401, 403, 404, 429, 500

**Security objectives**

- Use of Bcrypt hash for passwords with individual salt for each password.
- Permission system using roles for all routes (`@login_required`, `@admin_required`)
- Permissions for tasks so they can be seen only by their owner (server side check).
- Signed csrf token for all forms.
- Session time limit of 15 minutes and login limit (5 tries per minute).
- Security headers and content security policy on all responses.
- Audit log of admin actions, ownership violations, failed logins and logins.

## Project Structure

```
secure-tasks/
├── app/
│   ├── __init__.py       # Application factory, configuration, extensions, logging
│   ├── models.py         # User (role, password_hash) and Task (foreign key, cascade)
│   ├── forms.py          # RegisterForm, LoginForm, TaskForm and their validators
│   ├── routes.py         # Authentication, task CRUD, admin routes, error handlers
│   ├── decorators.py     # @admin_required (401 / 403 gate)
│   ├── templates/        # base, register, login, dashboard, task_form, admin, error
│   └── static/style.css  # External stylesheet (the CSP blocks inline styles)
├── tests/                # conftest.py, helpers.py, test_auth.py, test_tasks.py, test_security.py
├── docs/                 # Bandit and pip-audit reports
├── create_admin.py       # Offline administrator provisioning
├── run.py                # Entry point (127.0.0.1:5002, debug off)
├── pytest.ini            # pythonpath = . , testpaths = tests
├── requirements.txt      # Pinned dependencies
└── .env                  # SECRET_KEY (gitignored — never committed)
```

## Setup and Installation Instructions

1. **Clone the repository and create a virtual environment**

   ```powershell
   git clone https://github.com/ruchithareddy700/secure-tasks.git
   cd secure-tasks
   python -m venv venv
   .\venv\Scripts\Activate.ps1        # macOS/Linux: source venv/bin/activate
   ```

2. **Install dependencies**

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. **Configure the secret key** — the app reads `SECRET_KEY` from the environment and will not start without it.

   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Create `.env` in the project root with `SECRET_KEY=<the generated value>`. A template is provided in `.env.example`. `.env` is gitignored and must never be committed.

4. **Run the application**

   ```powershell
   python run.py
   ```

   Open <http://127.0.0.1:5002>. The database (`instance/tasks.db`) and the log (`security.log`) are created automatically.

5. **Create an administrator**

   ```powershell
   python create_admin.py
   ```

   Prompts for username, email and a hidden password (minimum 10 characters) and stores a Bcrypt hash with `role="admin"`.

## Usage Guidelines

| Action | Path | Who |
|---|---|---|
| Register / log in | `/register`, `/login` | Public |
| View own tasks | `/` | Any logged-in user |
| Create / edit / delete a task | `/task/new`, `/task/<id>/edit`, `/task/<id>/delete` | Task owner only |
| Admin panel and moderation | `/admin`, `/admin/task/<id>/delete`, `/admin/user/<id>/delete` | Administrator only |

- Sign up using username (3-30 alphanumeric chars or underscore) and password (at least 10 characters).
- Use **+ New task** to add a new task. Task can be edited/deleted on the task card. Deleting is done via POST form not link.
- Normal user will get **403** when accessing `/admin` (which is also logged) and **404** when trying to access someone else's task.
- For admin the row contains `(you)` rather than delete button. Not showing Admin link is just for show - decorator handles the access.

## Security Improvements

| Vulnerability | Mitigation in SecureTasks |
|---|---|
| Password disclosure from a database leak | Bcrypt hashing with a per-password salt; hashes never displayed, even to the administrator |
| SQL injection | SQLAlchemy ORM with bound parameters; no string-built SQL anywhere |
| Stored XSS | Jinja2 autoescaping, no safe-filter on user data, CSP `default-src 'self'` |
| CSRF | Flask-WTF `CSRFProtect` with a signed token on every form; state changes are POST-only |
| Broken access control / IDOR | `get_own_task_or_404()` checks ownership server-side and returns 404 rather than 403 |
| Privilege escalation | `role` is never accepted from a form; admins are created only by `create_admin.py` |
| Mass assignment | `user_id` is taken from `current_user.id`, never from the request |
| Brute force / credential stuffing | Login limited to 5 attempts per minute; identical error text prevents user enumeration |
| Session theft | `HttpOnly`, `SameSite=Lax` cookies with a 15-minute lifetime |
| Information leakage | Generic 400–500 pages; technical detail goes to `security.log` only |
| Vulnerable dependencies | pip-audit in the release checklist; PYSEC-2026-3721 found and remediated |

## Testing Process

**Tools:** pytest, pytest-cov (coverage), Bandit (SAST), pip-audit (software composition analysis).

```powershell
python -m pytest -v                                   # all 42 tests
python -m pytest --cov=app --cov-report=term-missing   # coverage
python -m bandit -r app run.py create_admin.py         # static analysis
python -m pip_audit -r requirements.txt                # dependency audit
```

Tests run against a fresh in-memory SQLite database per test with CSRF and rate limiting disabled for speed; dedicated tests re-enable each control to prove it works.

| Check | Result |
|---|---|
| Functional and security tests | **42 passed** (16 authentication, 10 task management, 16 security) |
| Statement coverage | **94%** of 228 statements (100% models and decorators, 95% forms, 91% routes) |
| Bandit SAST | **0 findings** across 316 lines, no suppressions |
| pip-audit | Requirements clean; PYSEC-2026-3721 in pip 26.1.2 fixed by upgrading to 26.3, then re-scanned and regression-tested |

**Key findings:** authentication, authorisation, CSRF, XSS, SQL injection and throttling behave as designed; the only defect found was an out-of-date pip, which was remediated. Reports are stored in [`docs/`](docs/).

## Contributions and References

Built with open-source libraries: [Flask](https://flask.palletsprojects.com/), Flask-SQLAlchemy, Flask-WTF/WTForms, Flask-Login, Flask-Bcrypt, Flask-Limiter, Flask-Talisman and python-dotenv; verified with pytest, pytest-cov, [Bandit](https://bandit.readthedocs.io/) and [pip-audit](https://pypi.org/project/pip-audit/). All are used under their respective licences.

1. OWASP Foundation, *OWASP Top 10:2021*. <https://owasp.org/Top10/>
2. OWASP Foundation, *Application Security Verification Standard 4.0.3*. <https://owasp.org/www-project-application-security-verification-standard/>
3. NIST, *Secure Software Development Framework (SSDF) v1.1*, SP 800-218, 2022.
4. N. Provos and D. Mazieres, "A Future-Adaptable Password Scheme", USENIX ATC, 1999.
5. Pallets Projects, *Flask Documentation*. <https://flask.palletsprojects.com/>
