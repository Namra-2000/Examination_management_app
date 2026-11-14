# Examination Management Portal (EMP)

A web-based Examination Management Portal developed using Flask, Flask-SQLAlchemy, SQLite, Jinja2 and Bootstrap. The application manages examination scheduling, student bookings, examiner evaluations and result publication.

## 1. Technologies Used

- Python
- Flask
- Flask-SQLAlchemy
- SQLite
- HTML and CSS
- Bootstrap
- Jinja2
- Flask-Login

## 2. User Roles

### Admin
- Admin login and dashboard
- Manage courses and examinations
- Create and manage evaluation rubrics
- Manage examiner accounts and approvals
- Review and approve or reject examination slots
- View examination bookings
- Publish examination results

### Examiner
- Examiner registration and login
- View assigned examinations
- Create examination slots
- View booked students
- Evaluate students using rubric-wise marks
- Save evaluation and remarks

### Student
- Student registration and login
- View available examinations
- Search examinations
- Book available examination slots
- Cancel bookings
- View published examination results

## 3. Project Structure

```text
ExaminationManagementPortal/
│
├── app.py
├── config.py
├── models.py
├── init_db.py
├── fix_rubric.py
├── migrate_slots.py
├── reset_password.py
├── requirements.txt
│
├── instance/
│   └── emp.db
│
├── static/
│   └── CSS and static files
│
├── templates/
│   ├── admin/
│   ├── examiner/
│   ├── student/
│   └── other HTML templates
│
├── README.md
└── venv/
```

*The database filename and template subfolders should be adjusted if they differ in your actual project.*

## 4. Installation and Setup (Windows)

Open PowerShell in the project directory.

Create a virtual environment:

```powershell
py -m venv venv
```

Activate it:

```powershell
venv\Scripts\activate
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Initialize the database only when setting up a new installation:

```powershell
python init_db.py
```

Run the application:

```powershell
python app.py
```

Open the application:

http://127.0.0.1:5000

## 5. Database

- SQLite is used as the database.
- Flask-SQLAlchemy handles database operations.
- User passwords are stored as password hashes.
- Database models include users, courses, examinations, rubrics, slots, bookings and evaluations.

**Important:** Do not run database initialization scripts against an existing database without checking their behavior. Back up the database before making schema changes.

## 6. Security and Validation

- Role-based access control for Admin, Examiner and Student.
- Password hashing.
- Duplicate examination booking prevention.
- Slot approval checks before student booking.
- Available-seat validation.
- Published results restricted to eligible students.

## 7. Testing

The following workflows have been tested manually:

- User registration and login.
- Admin slot approval.
- Student slot booking.
- Booking cancellation and seat restoration.
- Duplicate booking prevention.
- Examiner evaluation with rubric-wise marks.
- Result publication and student result viewing.
- Unauthorized access restrictions for Student and Examiner accounts.

## 8. Future Improvements

- CSRF protection.
- Improved validation and error handling.
- Examination slot editing and rescheduling.
- Examiner reassignment.
- Additional automated tests.
- Production deployment configuration.

## 9. Project Purpose

The purpose of this project is to simplify examination administration by providing a centralized platform for examination scheduling, slot allocation, student registration, evaluation and result management.