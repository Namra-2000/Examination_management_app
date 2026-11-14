from app import app
from models import db

with app.app_context():
    db.create_all()
    from app import User
    from werkzeug.security import generate_password_hash

    admin = User.query.filter_by(role="admin").first()
    if admin is None:
        db.session.add(User(
            name="System Administrator",
            email="admin@emp.local",
            password_hash=generate_password_hash("Admin@123"),
            role="admin",
            status="active",
        ))
        db.session.commit()
    print("Database created.")
    print("Development admin login: admin@emp.local / Admin@123")
    print("Change the development password before using real data.")
