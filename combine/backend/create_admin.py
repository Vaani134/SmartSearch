"""Create or reset the default admin user."""
from app import create_app
from extensions import db, bcrypt
from models.user import User

ADMIN_EMAIL = 'admin@example.com'
ADMIN_PASSWORD = 'admin123'

app = create_app()
with app.app_context():
    admin = User.query.filter_by(email=ADMIN_EMAIL).first()
    h = bcrypt.generate_password_hash(ADMIN_PASSWORD).decode('utf-8')

    if admin:
        admin.password_hash = h
        admin.is_active = True
        db.session.commit()
        print(f'Reset password for {ADMIN_EMAIL}')
    else:
        admin = User(
            email=ADMIN_EMAIL,
            password_hash=h,
            full_name='Admin User',
            role='admin',
            is_active=True,
        )
        db.session.add(admin)
        db.session.commit()
        print(f'Created admin user {ADMIN_EMAIL}')

    print(f'Login with: {ADMIN_EMAIL} / {ADMIN_PASSWORD}')
