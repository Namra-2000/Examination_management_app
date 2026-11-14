
from sqlalchemy import inspect, text
from app import app, db


with app.app_context():

    inspector = inspect(db.engine)

    columns = {
        column["name"]
        for column in inspector.get_columns("examination_slots")
    }

    if "approval_status" not in columns:

        with db.engine.begin() as connection:

            connection.execute(text("""
                ALTER TABLE examination_slots
                ADD COLUMN approval_status
                VARCHAR(20) NOT NULL DEFAULT 'approved'
            """))

        print("Approval column added successfully.")
        print("Existing slots have been marked as approved.")

    else:
        print("Approval column already exists. No changes needed.")

    print("Database migration completed successfully.")
