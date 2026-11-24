from flask import Flask
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect()

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri="memory://",
)


from config import Config
from .extensions import db, login_manager, socketio, migrate


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register CSRF token generation.
    # Enforcement remains disabled until frontend verification.
    csrf.init_app(app)

    # Initialize request rate limiting.
    limiter.init_app(app)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    socketio.init_app(app)

    # Flask-Login configuration
    login_manager.login_view = "views.login_page"

    # Import models
    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Register blueprints
    from .auth import auth_bp
    from .chat import chat_bp
    from .groups import groups_bp
    from .views import views_bp
    from .forwarding import forwarding_bp
    from .status import status_bp
    from .contacts import contacts_bp
    from .reels import reels_bp
    from .marketplace import marketplace_bp
    from .marketplace_driver_admin import marketplace_driver_admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(groups_bp)
    app.register_blueprint(views_bp)
    app.register_blueprint(forwarding_bp)
    app.register_blueprint(status_bp)
    app.register_blueprint(contacts_bp)
    app.register_blueprint(reels_bp)
    app.register_blueprint(marketplace_bp)
    app.register_blueprint(marketplace_driver_admin_bp)

    # BLACKPILL_DELIVERY_ASSIGNMENT_BLUEPRINT_V1
    from .marketplace_delivery_admin import marketplace_delivery_admin_bp
    app.register_blueprint(marketplace_delivery_admin_bp)

    # BLACKPILL_DRIVER_DELIVERY_BLUEPRINT_V1
    from .marketplace_driver_deliveries import marketplace_driver_deliveries_bp
    app.register_blueprint(marketplace_driver_deliveries_bp)

    # BLACKPILL_DELIVERY_VERIFICATION_BLUEPRINT_V1
    from app.marketplace_delivery_verification import marketplace_delivery_verification_bp
    app.register_blueprint(marketplace_delivery_verification_bp)

    # BLACKPILL_CUSTOMER_TRACKING_BLUEPRINT_V1
    from .marketplace_customer_tracking import (
        marketplace_customer_tracking_bp
    )
    app.register_blueprint(marketplace_customer_tracking_bp)

    @app.route("/")
    def home():
        return {
            "message": "Chat app backend is running!",
            "status": "success"
        }

    return app
