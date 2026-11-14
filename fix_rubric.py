from app import app
from models import db, Rubric

with app.app_context():
    rubric = Rubric.query.filter_by(
        criterion_name="Subject knowledge"
    ).first()

    if rubric:
        rubric.description = (
            "Understanding of Python concepts, syntax "
            "and programming fundamentals."
        )
        db.session.commit()
        print("Description corrected successfully.")
    else:
        print("Rubric not found.")