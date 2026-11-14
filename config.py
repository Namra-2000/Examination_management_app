import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:

    # Keep this key unchanged during local development.
    # Set SECRET_KEY as an environment variable before deployment.
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "emp-local-development-key-change-before-deployment-2026"
    )

    # SQLite database configuration
    SQLALCHEMY_DATABASE_URI = (
        "sqlite:///" +
        os.path.join(BASE_DIR, "instance", "examination.db")
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # CSRF protection
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
