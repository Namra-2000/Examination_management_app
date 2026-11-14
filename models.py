
from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


# ==================================================
# USER MODEL
# ==================================================

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(
        db.String(120), unique=True, nullable=False, index=True
    )
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    status = db.Column(
        db.String(20), nullable=False, default="active"
    )
    department = db.Column(db.String(120))
    created_at = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False
    )

    examiner_slots = db.relationship(
        "ExaminationSlot",
        back_populates="examiner",
        foreign_keys="ExaminationSlot.examiner_id"
    )

    student_bookings = db.relationship(
        "Booking",
        back_populates="student",
        foreign_keys="Booking.student_id"
    )


# ==================================================
# COURSE MODEL
# ==================================================

class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(
        db.String(20), default="active", nullable=False
    )

    examinations = db.relationship(
        "Examination",
        back_populates="course",
        cascade="all, delete-orphan"
    )


# ==================================================
# EXAMINATION MODEL
# ==================================================

class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id"), nullable=False
    )
    name = db.Column(db.String(150), nullable=False)
    exam_type = db.Column(db.String(30), nullable=False)
    duration_minutes = db.Column(
        db.Integer, nullable=False, default=30
    )
    maximum_marks = db.Column(
        db.Integer, nullable=False, default=100
    )

    slot_creation_start = db.Column(db.DateTime)
    slot_creation_end = db.Column(db.DateTime)
    booking_start = db.Column(db.DateTime)
    booking_end = db.Column(db.DateTime)

    status = db.Column(
        db.String(30), nullable=False, default="draft"
    )

    results_published = db.Column(
        db.Boolean, nullable=False, default=False
    )

    course = db.relationship(
        "Course", back_populates="examinations"
    )

    rubrics = db.relationship(
        "Rubric",
        back_populates="examination",
        cascade="all, delete-orphan"
    )

    slots = db.relationship(
        "ExaminationSlot",
        back_populates="examination",
        cascade="all, delete-orphan"
    )


# ==================================================
# RUBRIC MODEL
# ==================================================

class Rubric(db.Model):
    __tablename__ = "rubrics"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=False
    )
    criterion_name = db.Column(db.String(150), nullable=False)
    maximum_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(
        db.Float, nullable=False, default=1
    )
    description = db.Column(db.Text)

    examination = db.relationship(
        "Examination", back_populates="rubrics"
    )


# ==================================================
# EXAMINATION SLOT MODEL
# ==================================================

class ExaminationSlot(db.Model):
    __tablename__ = "examination_slots"

    id = db.Column(db.Integer, primary_key=True)

    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=False
    )

    examiner_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False
    )

    exam_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)

    capacity = db.Column(
        db.Integer, nullable=False, default=1
    )

    # Seat availability status
    status = db.Column(
        db.String(20), nullable=False, default="available"
    )

    # Admin approval status
    approval_status = db.Column(
        db.String(20), nullable=False, default="pending"
    )

    examination = db.relationship(
        "Examination", back_populates="slots"
    )

    examiner = db.relationship(
        "User",
        back_populates="examiner_slots",
        foreign_keys=[examiner_id]
    )

    bookings = db.relationship(
        "Booking",
        back_populates="slot",
        cascade="all, delete-orphan"
    )

    @property
    def booked_count(self):
        return sum(
            1 for booking in self.bookings
            if booking.status == "booked"
        )

    @property
    def available_seats(self):
        return max(
            0, self.capacity - self.booked_count
        )


# ==================================================
# BOOKING MODEL
# ==================================================

class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False
    )

    slot_id = db.Column(
        db.Integer, db.ForeignKey("examination_slots.id"), nullable=False
    )

    booked_at = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False
    )

    status = db.Column(
        db.String(20), nullable=False, default="booked"
    )

    student = db.relationship(
        "User",
        back_populates="student_bookings",
        foreign_keys=[student_id]
    )

    slot = db.relationship(
        "ExaminationSlot", back_populates="bookings"
    )

    evaluation = db.relationship(
        "Evaluation",
        back_populates="booking",
        uselist=False,
        cascade="all, delete-orphan"
    )


# ==================================================
# EVALUATION MODEL
# ==================================================

class Evaluation(db.Model):
    __tablename__ = "evaluations"

    id = db.Column(db.Integer, primary_key=True)

    booking_id = db.Column(
        db.Integer, db.ForeignKey("bookings.id"),
        unique=True, nullable=False
    )

    examiner_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False
    )

    total_marks = db.Column(
        db.Float, nullable=False, default=0
    )

    remarks = db.Column(db.Text)

    submitted_at = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False
    )

    booking = db.relationship(
        "Booking", back_populates="evaluation"
    )

    examiner = db.relationship(
        "User", foreign_keys=[examiner_id]
    )

    details = db.relationship(
        "EvaluationDetail",
        back_populates="evaluation",
        cascade="all, delete-orphan"
    )


# ==================================================
# EVALUATION DETAIL MODEL
# ==================================================

class EvaluationDetail(db.Model):
    __tablename__ = "evaluation_details"

    id = db.Column(db.Integer, primary_key=True)

    evaluation_id = db.Column(
        db.Integer, db.ForeignKey("evaluations.id"), nullable=False
    )

    rubric_id = db.Column(
        db.Integer, db.ForeignKey("rubrics.id"), nullable=False
    )

    marks_awarded = db.Column(
        db.Float, nullable=False, default=0
    )

    evaluation = db.relationship(
        "Evaluation", back_populates="details"
    )

    rubric = db.relationship("Rubric")
