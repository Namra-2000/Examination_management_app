from datetime import datetime
from functools import wraps
from pathlib import Path
import math

from flask import Flask, flash, redirect, render_template, request, url_for, abort
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from models import (
    db,
    User,
    Course,
    Examination,
    ExaminationSlot,
    Booking,
    Rubric,
    Evaluation,
    EvaluationDetail,
)


# ==================================================
# APPLICATION CONFIGURATION
# ==================================================

app = Flask(__name__)
app.config.from_object(Config)

Path(app.instance_path).mkdir(parents=True, exist_ok=True)

csrf = CSRFProtect(app)

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)


# ==================================================
# LOGIN MANAGEMENT AND ROLE PROTECTION
# ==================================================

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)

            if current_user.status != "active":
                logout_user()
                flash(
                    "Your account is not active yet. Please contact the administrator.",
                    "warning",
                )
                return redirect(url_for("login"))

            return view(*args, **kwargs)

        return wrapped

    return decorator


# ==================================================
# DATABASE INITIALIZATION COMMAND
# ==================================================

@app.cli.command("init-db")
def init_db_command():
    db.create_all()

    admin = User.query.filter_by(role="admin").first()

    if not admin:
        admin = User(
            name="System Administrator",
            email="admin@emp.local",
            password_hash=generate_password_hash("Admin@123"),
            role="admin",
            status="active",
        )
        db.session.add(admin)
        db.session.commit()

    print("Database initialized.")


# ==================================================
# HOME
# ==================================================

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


# ==================================================
# REGISTRATION
# ==================================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "")
        department = request.form.get("department", "").strip()

        if (
            not name
            or not email
            or len(password) < 8
            or role not in {"examiner", "student"}
        ):
            flash(
                "Enter all required details. Password must be at least 8 characters.",
                "danger",
            )
            return render_template("register.html")

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
            return render_template("register.html")

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role=role,
            status="pending" if role == "examiner" else "active",
            department=department or None,
        )

        db.session.add(user)
        db.session.commit()

        if role == "examiner":
            flash(
                "Registration submitted. An administrator must approve your account.",
                "success",
            )
        else:
            flash("Registration successful. You can now log in.", "success")

        return redirect(url_for("login"))

    return render_template("register.html")


# ==================================================
# LOGIN
# ==================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            if user.status != "active":
                flash("Your account is pending approval or inactive.", "warning")
                return render_template("login.html")

            login_user(user)
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


# ==================================================
# LOGOUT
# ==================================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ==================================================
# ROLE-BASED DASHBOARD REDIRECTION
# ==================================================

@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.status != "active":
        logout_user()
        flash("Your account is not active.", "warning")
        return redirect(url_for("login"))

    if current_user.role == "admin":
        return redirect(url_for("admin_dashboard"))

    if current_user.role == "examiner":
        return redirect(url_for("examiner_dashboard"))

    return redirect(url_for("student_dashboard"))


# ==================================================
# ADMIN DASHBOARD
# ==================================================

@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    stats = {
        "courses": Course.query.count(),
        "examinations": Examination.query.count(),
        "examiners": User.query.filter_by(role="examiner").count(),
        "students": User.query.filter_by(role="student").count(),
        "slots": ExaminationSlot.query.count(),
        "bookings": Booking.query.count(),
        "pending_examiners": User.query.filter_by(
            role="examiner", status="pending"
        ).count(),
    }

    return render_template("admin/dashboard.html", stats=stats)


# ==================================================
# ADMIN: EXAMINER MANAGEMENT
# ==================================================

@app.route("/admin/examiners")
@role_required("admin")
def manage_examiners():
    examiners = User.query.filter_by(role="examiner").order_by(User.name).all()
    return render_template("admin/examiners.html", examiners=examiners)


@app.route("/admin/examiners/<int:user_id>/status", methods=["POST"])
@role_required("admin")
def set_examiner_status(user_id):
    examiner = db.session.get(User, user_id)

    if not examiner or examiner.role != "examiner":
        abort(404)

    action = request.form.get("action")

    if action == "approve":
        examiner.status = "active"
    elif action == "deactivate":
        examiner.status = "inactive"
    elif action == "reactivate":
        examiner.status = "active"
    else:
        abort(400)

    db.session.commit()
    flash(f"Updated examiner status to {examiner.status}.", "success")
    return redirect(url_for("manage_examiners"))


# ==================================================
# ADMIN: COURSE MANAGEMENT
# ==================================================

@app.route("/admin/courses", methods=["GET", "POST"])
@role_required("admin")
def courses():
    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()

        if not code or not name:
            flash("Course code and name are required.", "danger")
        elif Course.query.filter_by(code=code).first():
            flash("That course code already exists.", "danger")
        else:
            db.session.add(
                Course(
                    code=code,
                    name=name,
                    description=description or None,
                )
            )
            db.session.commit()
            flash("Course created successfully.", "success")
            return redirect(url_for("courses"))

    all_courses = Course.query.order_by(Course.code).all()
    return render_template("admin/courses.html", courses=all_courses)


@app.route("/admin/courses/<int:course_id>/status", methods=["POST"])
@role_required("admin")
def course_status(course_id):
    course = db.session.get(Course, course_id)

    if not course:
        abort(404)

    course.status = "inactive" if course.status == "active" else "active"
    db.session.commit()
    flash("Course status updated.", "success")
    return redirect(url_for("courses"))


@app.route("/admin/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_course(course_id):
    course = db.session.get(Course, course_id)

    if not course:
        abort(404)

    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()

        if not code or not name:
            flash("Course code and name are required.", "danger")
        else:
            duplicate = Course.query.filter(
                Course.code == code,
                Course.id != course.id,
            ).first()

            if duplicate:
                flash("This course code already exists.", "danger")
            else:
                course.code = code
                course.name = name
                course.description = description or None
                db.session.commit()
                flash("Course updated successfully.", "success")
                return redirect(url_for("courses"))

    return render_template("admin/edit_course.html", course=course)


@app.route("/admin/courses/<int:course_id>/delete", methods=["POST"])
@role_required("admin")
def delete_course(course_id):
    course = db.session.get(Course, course_id)

    if not course:
        abort(404)

    linked_exam = Examination.query.filter_by(course_id=course.id).first()

    if linked_exam:
        flash(
            "This course cannot be deleted because examinations are associated with it.",
            "danger",
        )
        return redirect(url_for("courses"))

    db.session.delete(course)
    db.session.commit()
    flash("Course deleted successfully.", "success")
    return redirect(url_for("courses"))


# ==================================================
# ADMIN: EXAMINATION MANAGEMENT
# ==================================================

@app.route("/admin/examinations", methods=["GET", "POST"])
@role_required("admin")
def examinations():
    courses_list = Course.query.filter_by(status="active").order_by(Course.code).all()

    if request.method == "POST":
        try:
            course_id = int(request.form.get("course_id", ""))
            duration = int(request.form.get("duration_minutes", "30"))
            maximum_marks = int(request.form.get("maximum_marks", "100"))
        except (ValueError, TypeError):
            flash("Choose a course and enter valid numeric values.", "danger")
            return render_template(
                "admin/examinations.html",
                courses=courses_list,
                examinations=Examination.query.all(),
            )

        name = request.form.get("name", "").strip()
        exam_type = request.form.get("exam_type", "")
        course = db.session.get(Course, course_id)

        if (
            not course
            or course.status != "active"
            or not name
            or exam_type not in {"Viva", "Practical", "Project Demo", "Assessment"}
            or duration <= 0
            or maximum_marks <= 0
        ):
            flash("Please enter valid examination details.", "danger")
        else:
            exam = Examination(
                course_id=course_id,
                name=name,
                exam_type=exam_type,
                duration_minutes=duration,
                maximum_marks=maximum_marks,
            )
            db.session.add(exam)
            db.session.commit()
            flash("Examination created in Draft status.", "success")
            return redirect(url_for("examinations"))

    all_exams = Examination.query.order_by(Examination.id.desc()).all()
    return render_template(
        "admin/examinations.html",
        courses=courses_list,
        examinations=all_exams,
    )


@app.route("/admin/examinations/<int:exam_id>/status", methods=["POST"])
@role_required("admin")
def examination_status(exam_id):
    exam = db.session.get(Examination, exam_id)

    if not exam:
        abort(404)

    allowed = {"draft", "slot_creation", "booking_open", "closed", "completed"}
    new_status = request.form.get("status")

    if new_status not in allowed:
        abort(400)

    exam.status = new_status
    db.session.commit()
    flash("Examination status updated.", "success")
    return redirect(url_for("examinations"))


# ==================================================
# ADMIN: RUBRIC MANAGEMENT
# ==================================================

@app.route("/admin/rubrics", methods=["GET", "POST"])
@role_required("admin")
def rubrics():
    exams = Examination.query.order_by(Examination.name).all()

    if request.method == "POST":
        try:
            exam_id = int(request.form.get("examination_id", ""))
            max_marks = float(request.form.get("maximum_marks", ""))
            weightage = float(request.form.get("weightage", "1"))
        except (ValueError, TypeError):
            flash("Enter valid marks and weightage.", "danger")
            return render_template(
                "admin/rubrics.html",
                exams=exams,
                rubrics=Rubric.query.all(),
            )

        criterion = request.form.get("criterion_name", "").strip()
        description = request.form.get("description", "").strip()
        exam = db.session.get(Examination, exam_id)

        if (
            not exam
            or not criterion
            or not math.isfinite(max_marks)
            or not math.isfinite(weightage)
            or max_marks <= 0
            or weightage <= 0
        ):
            flash("Please provide valid rubric details.", "danger")
        else:
            db.session.add(
                Rubric(
                    examination_id=exam_id,
                    criterion_name=criterion,
                    maximum_marks=max_marks,
                    weightage=weightage,
                    description=description,
                )
            )
            db.session.commit()
            flash("Rubric criterion created.", "success")
            return redirect(url_for("rubrics"))

    return render_template(
        "admin/rubrics.html",
        exams=exams,
        rubrics=Rubric.query.order_by(Rubric.id.desc()).all(),
    )


# ==================================================
# ADMIN: VIEW AND APPROVE EXAMINATION SLOTS
# ==================================================

@app.route("/admin/slots")
@role_required("admin")
def all_slots():
    slots = ExaminationSlot.query.order_by(
        ExaminationSlot.exam_date,
        ExaminationSlot.start_time,
    ).all()

    return render_template("admin/slots.html", slots=slots)


@app.route("/admin/slots/<int:slot_id>/approval", methods=["POST"])
@role_required("admin")
def approve_slot(slot_id):
    slot = db.session.get(ExaminationSlot, slot_id)

    if not slot:
        abort(404)

    action = request.form.get("action")

    if action == "approve":
        slot.approval_status = "approved"
        db.session.commit()
        flash("Examination slot approved successfully.", "success")

    elif action == "reject":
        if slot.booked_count > 0:
            flash("This slot has existing bookings and cannot be rejected.", "danger")
            return redirect(url_for("all_slots"))

        slot.approval_status = "rejected"
        db.session.commit()
        flash("Examination slot rejected.", "warning")

    else:
        abort(400)

    return redirect(url_for("all_slots"))


# ==================================================
# ADMIN: VIEW ALL BOOKINGS
# ==================================================

@app.route("/admin/bookings")
@role_required("admin")
def all_bookings():
    bookings = Booking.query.order_by(Booking.booked_at.desc()).all()
    return render_template("admin/bookings.html", bookings=bookings)


# ==================================================
# EXAMINER DASHBOARD
# ==================================================

@app.route("/examiner")
@role_required("examiner")
def examiner_dashboard():
    slots = ExaminationSlot.query.filter_by(
        examiner_id=current_user.id
    ).order_by(ExaminationSlot.exam_date).all()

    pending = Booking.query.join(ExaminationSlot).filter(
        ExaminationSlot.examiner_id == current_user.id,
        Booking.status == "booked",
        ~Booking.evaluation.has(),
    ).count()

    return render_template(
        "examiner/dashboard.html",
        slots=slots,
        pending=pending,
    )


# ==================================================
# EXAMINER: CREATE AND VIEW SLOTS
# ==================================================

@app.route("/examiner/slots", methods=["GET", "POST"])
@role_required("examiner")
def examiner_slots():
    if request.method == "POST":
        try:
            exam_id = int(request.form.get("examination_id", ""))
            capacity = int(request.form.get("capacity", "1"))
            exam_date = datetime.strptime(
                request.form.get("exam_date", ""), "%Y-%m-%d"
            ).date()
            start_time = datetime.strptime(
                request.form.get("start_time", ""), "%H:%M"
            ).time()
            end_time = datetime.strptime(
                request.form.get("end_time", ""), "%H:%M"
            ).time()
        except (ValueError, TypeError):
            flash("Enter a valid examination, date, time and capacity.", "danger")
            return redirect(url_for("examiner_slots"))

        exam = db.session.get(Examination, exam_id)

        if (
            not exam
            or exam.status != "slot_creation"
            or exam.course.status != "active"
            or capacity < 1
            or start_time >= end_time
        ):
            flash(
                "Slots can only be created for an active course examination "
                "in Slot Creation status. Check capacity and time.",
                "danger",
            )
        else:
            slot = ExaminationSlot(
                examination_id=exam_id,
                examiner_id=current_user.id,
                exam_date=exam_date,
                start_time=start_time,
                end_time=end_time,
                capacity=capacity,
            )
            db.session.add(slot)
            db.session.commit()
            flash("Slot created.", "success")
            return redirect(url_for("examiner_slots"))

    slots = ExaminationSlot.query.filter_by(
        examiner_id=current_user.id
    ).order_by(ExaminationSlot.exam_date).all()

    available_exams = Examination.query.filter_by(status="slot_creation").all()

    return render_template(
        "examiner/slots.html",
        exams=available_exams,
        slots=slots,
    )


# ==================================================
# EXAMINER: VIEW STUDENTS IN A SLOT
# ==================================================

@app.route("/examiner/slots/<int:slot_id>/students")
@role_required("examiner")
def examiner_slot_students(slot_id):
    slot = db.session.get(ExaminationSlot, slot_id)

    if not slot or slot.examiner_id != current_user.id:
        abort(404)

    bookings = Booking.query.filter_by(
        slot_id=slot_id,
        status="booked",
    ).all()

    return render_template(
        "examiner/students.html",
        slot=slot,
        bookings=bookings,
    )


# ==================================================
# EXAMINER: EVALUATE STUDENT
# ==================================================

@app.route("/examiner/bookings/<int:booking_id>/evaluate", methods=["GET", "POST"])
@role_required("examiner")
def evaluate_booking(booking_id):
    booking = db.session.get(Booking, booking_id)

    if (
        not booking
        or booking.status != "booked"
        or booking.slot.examiner_id != current_user.id
    ):
        abort(404)

    existing = booking.evaluation

    rubric_rows = Rubric.query.filter_by(
        examination_id=booking.slot.examination_id
    ).order_by(Rubric.id).all()

    saved_marks = {
        detail.rubric_id: detail.marks_awarded
        for detail in existing.details
    } if existing else {}

    if request.method == "POST":
        if not rubric_rows:
            flash("Add rubric criteria before evaluating this student.", "danger")
            return render_template(
                "examiner/evaluate.html",
                booking=booking,
                rubrics=rubric_rows,
                evaluation=existing,
                saved_marks=saved_marks,
            )

        criterion_marks = {}
        total_marks = 0.0

        try:
            for rubric in rubric_rows:
                raw_value = request.form.get(
                    f"rubric_{rubric.id}", ""
                ).strip()

                if not raw_value:
                    raise ValueError(
                        f"Enter marks for {rubric.criterion_name}."
                    )

                marks = float(raw_value)

                if not math.isfinite(marks):
                    raise ValueError(
                        f"Enter a valid number for {rubric.criterion_name}."
                    )

                if marks < 0 or marks > rubric.maximum_marks:
                    raise ValueError(
                        f"{rubric.criterion_name}: marks must be between "
                        f"0 and {rubric.maximum_marks:g}."
                    )

                criterion_marks[rubric.id] = marks
                total_marks += marks

        except ValueError as error:
            flash(str(error) or "Enter valid numeric marks.", "danger")
            return render_template(
                "examiner/evaluate.html",
                booking=booking,
                rubrics=rubric_rows,
                evaluation=existing,
                saved_marks=saved_marks,
            )

        exam_maximum = booking.slot.examination.maximum_marks

        if total_marks > exam_maximum:
            flash(
                f"Total rubric marks ({total_marks:g}) exceed the examination "
                f"maximum ({exam_maximum:g}). Check the rubric configuration.",
                "danger",
            )
            return render_template(
                "examiner/evaluate.html",
                booking=booking,
                rubrics=rubric_rows,
                evaluation=existing,
                saved_marks=saved_marks,
            )

        remarks = request.form.get("remarks", "").strip()

        evaluation = existing or Evaluation(
            booking_id=booking.id,
            examiner_id=current_user.id,
        )

        evaluation.total_marks = total_marks
        evaluation.remarks = remarks
        evaluation.submitted_at = datetime.utcnow()

        if not existing:
            db.session.add(evaluation)
            db.session.flush()

        existing_details = {
            detail.rubric_id: detail
            for detail in evaluation.details
        }

        for rubric in rubric_rows:
            marks = criterion_marks[rubric.id]
            detail = existing_details.get(rubric.id)

            if detail:
                detail.marks_awarded = marks
            else:
                db.session.add(
                    EvaluationDetail(
                        evaluation_id=evaluation.id,
                        rubric_id=rubric.id,
                        marks_awarded=marks,
                    )
                )

        current_rubric_ids = {rubric.id for rubric in rubric_rows}

        for detail in list(evaluation.details):
            if detail.rubric_id not in current_rubric_ids:
                db.session.delete(detail)

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception("Failed to save evaluation")
            flash("Unable to save the evaluation. Please try again.", "danger")
            return render_template(
                "examiner/evaluate.html",
                booking=booking,
                rubrics=rubric_rows,
                evaluation=existing,
                saved_marks=saved_marks,
            )

        flash(
            f"Evaluation saved: {total_marks:g}/{exam_maximum:g}. "
            "Results remain hidden until the Admin publishes them.",
            "success",
        )
        return redirect(
            url_for("examiner_slot_students", slot_id=booking.slot_id)
        )

    return render_template(
        "examiner/evaluate.html",
        booking=booking,
        rubrics=rubric_rows,
        evaluation=existing,
        saved_marks=saved_marks,
    )


# ==================================================
# STUDENT DASHBOARD
# ==================================================

@app.route("/student")
@role_required("student")
def student_dashboard():
    bookings = Booking.query.filter_by(
        student_id=current_user.id
    ).order_by(Booking.booked_at.desc()).all()

    exams = Examination.query.filter(
        Examination.status.in_(
            ["booking_open", "slot_creation", "closed", "completed"]
        )
    ).all()

    return render_template(
        "student/dashboard.html",
        bookings=bookings,
        exams=exams,
    )


# ==================================================
# STUDENT: VIEW AND SEARCH EXAMINATIONS
# ==================================================

@app.route("/student/examinations")
@role_required("student")
def student_examinations():
    search = request.args.get("q", "").strip()

    query = Examination.query.filter_by(status="booking_open")

    if search:
        query = query.filter(Examination.name.ilike(f"%{search}%"))

    exams = query.order_by(Examination.name).all()

    slots = ExaminationSlot.query.filter_by(
        status="available",
        approval_status="approved",
    ).order_by(
        ExaminationSlot.exam_date,
        ExaminationSlot.start_time,
    ).all()

    slots = [
        slot for slot in slots
        if slot.examination.status == "booking_open"
        and slot.examination.course.status == "active"
        and slot.available_seats > 0
        and (not search or search.lower() in slot.examination.name.lower())
    ]

    return render_template(
        "student/examinations.html",
        exams=exams,
        slots=slots,
        search=search,
    )


# ==================================================
# STUDENT: BOOK APPROVED EXAMINATION SLOT
# ==================================================

@app.route("/student/book/<int:slot_id>", methods=["POST"])
@role_required("student")
def book_slot(slot_id):
    slot = db.session.get(ExaminationSlot, slot_id)

    if not slot:
        flash("Examination slot not found.", "danger")
        return redirect(url_for("student_examinations"))

    if slot.approval_status != "approved":
        flash("This slot has not been approved by the administrator.", "danger")
        return redirect(url_for("student_examinations"))

    if slot.available_seats <= 0:
        slot.status = "full"
        db.session.commit()
        flash("This slot is full.", "warning")
        return redirect(url_for("student_examinations"))

    if slot.status != "available":
        flash("This slot is not available.", "danger")
        return redirect(url_for("student_examinations"))

    exam = slot.examination
    now = datetime.now()

    if exam.status != "booking_open":
        flash("Booking is not open for this examination.", "warning")
        return redirect(url_for("student_examinations"))

    if (
        (exam.booking_start and now < exam.booking_start)
        or (exam.booking_end and now > exam.booking_end)
    ):
        flash("The booking period is not currently open.", "warning")
        return redirect(url_for("student_examinations"))

    duplicate = Booking.query.join(ExaminationSlot).filter(
        Booking.student_id == current_user.id,
        Booking.status == "booked",
        ExaminationSlot.examination_id == exam.id,
    ).first()

    if duplicate:
        flash(
            "You already have an active booking for this examination.",
            "warning",
        )
        return redirect(url_for("student_examinations"))

    booking = Booking(
        student_id=current_user.id,
        slot=slot,
    )

    db.session.add(booking)
    db.session.flush()

    if slot.available_seats <= 0:
        slot.status = "full"

    db.session.commit()

    flash("Examination slot booked successfully.", "success")
    return redirect(url_for("student_dashboard"))


# ==================================================
# STUDENT: CANCEL BOOKING
# ==================================================

@app.route("/student/bookings/<int:booking_id>/cancel", methods=["POST"])
@role_required("student")
def cancel_booking(booking_id):
    booking = db.session.get(Booking, booking_id)

    if (
        not booking
        or booking.student_id != current_user.id
        or booking.status != "booked"
    ):
        abort(404)

    exam = booking.slot.examination
    now = datetime.now()

    if exam.booking_end and now > exam.booking_end:
        flash("The cancellation deadline has passed.", "danger")
    else:
        booking.status = "cancelled"

        if booking.slot.status == "full":
            booking.slot.status = "available"

        db.session.commit()
        flash(
            "Booking cancelled. Your booking history is preserved.",
            "success",
        )

    return redirect(url_for("student_dashboard"))


# ==================================================
# STUDENT: VIEW PUBLISHED RESULTS
# ==================================================

@app.route("/student/results")
@role_required("student")
def student_results():
    bookings = Booking.query.filter_by(
        student_id=current_user.id
    ).all()

    visible = [
        booking for booking in bookings
        if booking.evaluation
        and booking.slot.examination.results_published
    ]

    return render_template("student/results.html", bookings=visible)


# ==================================================
# ADMIN: PUBLISH RESULTS
# ==================================================

@app.route("/admin/examinations/<int:exam_id>/publish", methods=["POST"])
@role_required("admin")
def publish_results(exam_id):
    exam = db.session.get(Examination, exam_id)

    if not exam:
        abort(404)

    exam.results_published = True
    db.session.commit()

    flash("Results published for this examination.", "success")
    return redirect(url_for("examinations"))


# ==================================================
# ERROR HANDLERS
# ==================================================

@app.errorhandler(403)
def forbidden(_error):
    return render_template(
        "error.html",
        code=403,
        message="You do not have permission to access this page.",
    ), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template(
        "error.html",
        code=404,
        message="The requested page was not found.",
    ), 404


@app.errorhandler(400)
def bad_request(_error):
    return render_template(
        "error.html",
        code=400,
        message="Invalid request. Please refresh the page and try again.",
    ), 400


# ==================================================
# RUN APPLICATION
# ==================================================

if __name__ == "__main__":
    app.run(debug=True)
