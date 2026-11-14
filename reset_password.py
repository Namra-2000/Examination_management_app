from getpass import getpass
from werkzeug.security import generate_password_hash
from app import app
from models import db, User

with app.app_context():

    rahul = User.query.filter_by(
        name="Rahul Sharma",
        role="examiner"
    ).first()

    if not rahul:
        print("Rahul Sharma not found.")
    else:
        new_password = getpass("Enter new password: ")

        if len(new_password) < 8:
            print("Password must be at least 8 characters.")
        else:
            rahul.password_hash = generate_password_hash(new_password)
            db.session.commit()
            print("Rahul's password updated successfully.")