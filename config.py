import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    if not SECRET_KEY:
        raise RuntimeError(
            "SECRET_KEY is required. Configure it in the environment."
        )

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "postgresql://localhost/chatapp"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Temporarily disable CSRF enforcement during integration.
    WTF_CSRF_ENABLED = True


    # Prevent JavaScript from reading the session cookie.
    SESSION_COOKIE_HTTPONLY = True

    # Reduce cross-site cookie exposure.
    SESSION_COOKIE_SAMESITE = "Lax"

    # Enable HTTPS-only cookies in production.
    # Keep False for local HTTP development.
    SESSION_COOKIE_SECURE = (
        os.getenv("SESSION_COOKIE_SECURE", "false").lower()
        == "true"
    )

    # Apply the same protection to remember-me cookies.
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE

