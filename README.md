# DocToPDF

A SaaS-style web application that converts Word documents (.doc/.docx) to PDF — built with Flask, PostgreSQL (Neon), and LibreOffice headless.

---

## Features

- **User authentication** — register, login, logout with JWT (httpOnly cookies) + bcrypt password hashing
- **Word → PDF conversion** — powered by LibreOffice headless, no MS Word needed
- **Conversion history** — every conversion logged; users can download their own PDFs
- **Admin panel** — manage users (activate/deactivate), view all conversions, stats dashboard
- **Security** — file extension + magic-byte validation, 15 MB size limit, rate limiting, CSRF protection
- **Auto cleanup** — uploaded and converted files deleted after 60 minutes

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Flask 3 |
| Database | PostgreSQL via Neon (serverless) |
| ORM / Migrations | SQLAlchemy + Flask-Migrate (Alembic) |
| Auth | Flask-JWT-Extended + flask-bcrypt |
| Conversion | LibreOffice headless (`soffice`) via subprocess |
| Frontend | Jinja2 templates + Bootstrap 5 |
| Deployment | Docker (with LibreOffice) + Render / Railway |

---

## Quick Start (Local)

### 1. Prerequisites

- Python 3.11+
- LibreOffice installed (`soffice` on PATH)
- A [Neon](https://neon.tech) Postgres project (free tier works)

### 2. Clone and install

```bash
git clone https://github.com/SohaAyub/sohaPDF.git
cd sohaPDF/doctopdf
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env — fill in DATABASE_URL, FLASK_SECRET_KEY, JWT_SECRET_KEY
```

### 4. Run migrations

```bash
flask db upgrade
```

### 5. Create admin user

```bash
python create_admin.py
```

### 6. Start the server

```bash
flask run
# Open http://localhost:5000
```

---

## Docker (Local Dev)

```bash
cd doctopdf
docker compose up --build
# App at http://localhost:8000
```

---

## Deployment (Render / Railway)

1. Push to GitHub
2. Create a Web Service → Docker runtime
3. Set environment variables: `DATABASE_URL`, `FLASK_SECRET_KEY`, `JWT_SECRET_KEY`, `FLASK_ENV=production`
4. The `CMD` in the Dockerfile runs `flask db upgrade` automatically on each deploy

---

## Project Structure

```
doctopdf/
├── app/
│   ├── __init__.py       # App factory
│   ├── config.py         # Config from .env
│   ├── models.py         # User, Conversion models
│   ├── extensions.py     # db, jwt, bcrypt, migrate, limiter, csrf
│   ├── auth/             # Register, login, logout, /me
│   ├── convert/          # Upload, convert, history, download
│   └── admin/            # Users, conversions, stats (admin only)
├── migrations/           # Alembic migrations
├── tests/                # pytest test suite
├── cleanup_job.py        # Deletes stale files (cron-ready)
├── create_admin.py       # One-time admin user creation script
├── run.py                # WSGI entry point
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## Default Admin Credentials (development only)

| Field | Value |
|---|---|
| Email | `admin@doctopdf.com` |
| Password | `Admin@1234` |

> Change these immediately in any shared or production environment.

---

## License

MIT
