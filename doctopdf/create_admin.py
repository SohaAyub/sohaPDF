"""
Run once to create the first admin user.
Usage:  .venv\Scripts\python.exe create_admin.py
"""
from app import create_app
from app.extensions import db, bcrypt
from app.models import User

app = create_app()
with app.app_context():
    existing = User.query.filter_by(email="admin@doctopdf.com").first()
    if existing:
        print("Admin already exists:", existing.email)
    else:
        admin = User(
            email="admin@doctopdf.com",
            password_hash=bcrypt.generate_password_hash("Admin@1234").decode(),
            full_name="Admin",
            role="admin",
            is_active=True,
        )
        db.session.add(admin)
        db.session.commit()
        print("=" * 40)
        print("Admin user created successfully!")
        print("Email:    admin@doctopdf.com")
        print("Password: Admin@1234")
        print("=" * 40)
