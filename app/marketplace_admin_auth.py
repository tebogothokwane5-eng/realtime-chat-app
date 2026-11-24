"""
BLACK PILL marketplace administrator authorization.

BLACKPILL_MARKETPLACE_ADMIN_AUTH_V1

Only authenticated users with an active MarketplaceAdmin
record may access administrator-protected endpoints.
"""

from functools import wraps

from flask import jsonify
from flask_login import current_user

from app.extensions import db
from app.models import MarketplaceAdmin


def marketplace_admin_required(view_function):
    """
    Restrict a Flask endpoint to active marketplace admins.

    This decorator does not grant administrator privileges.
    Administrator records must be provisioned separately
    through a trusted administrative procedure.
    """

    @wraps(view_function)
    def decorated_view(*args, **kwargs):

        if not current_user.is_authenticated:
            return jsonify({
                "error": "Authentication required."
            }), 401

        admin = db.session.query(
            MarketplaceAdmin
        ).filter_by(
            user_id=current_user.id,
            is_active=True
        ).first()

        if admin is None:
            return jsonify({
                "error": "Marketplace administrator access required."
            }), 403

        return view_function(*args, **kwargs)

    return decorated_view

# ================================================================
# CANDY_MARKETPLACE_PERMISSION_REQUIRED_V1
# Granular marketplace administrator RBAC authorization.
# ================================================================

def marketplace_permission_required(permission_name):
    """
    Require an active marketplace administrator with an assigned
    role containing the specified permission.

    Permissions are resolved from PostgreSQL for each request.

    An administrator without the required permission is denied.
    """

    if not isinstance(permission_name, str):
        raise TypeError("Permission name must be a string.")

    permission_name = permission_name.strip()

    if not permission_name:
        raise ValueError("Permission name cannot be empty.")

    def decorator(view_function):

        @wraps(view_function)
        def decorated_view(*args, **kwargs):

            if not current_user.is_authenticated:
                return jsonify({
                    "error": "Authentication required."
                }), 401

            from app.models import (
                MarketplaceAdminRole,
                MarketplaceAdminPermission,
                MarketplaceAdminRolePermission,
                MarketplaceAdminRoleAssignment,
            )

            admin = (
                db.session.query(MarketplaceAdmin)
                .filter_by(
                    user_id=current_user.id,
                    is_active=True,
                )
                .first()
            )

            if admin is None:
                return jsonify({
                    "error": "Marketplace administrator access required."
                }), 403

            permission_exists = (
                db.session.query(
                    MarketplaceAdminPermission.id
                )
                .join(
                    MarketplaceAdminRolePermission,
                    MarketplaceAdminRolePermission.permission_id
                    == MarketplaceAdminPermission.id,
                )
                .join(
                    MarketplaceAdminRole,
                    MarketplaceAdminRole.id
                    == MarketplaceAdminRolePermission.role_id,
                )
                .join(
                    MarketplaceAdminRoleAssignment,
                    MarketplaceAdminRoleAssignment.role_id
                    == MarketplaceAdminRole.id,
                )
                .filter(
                    MarketplaceAdminRoleAssignment.admin_id
                    == admin.id,
                    MarketplaceAdminPermission.name
                    == permission_name,
                )
                .first()
            )

            if permission_exists is None:
                return jsonify({
                    "error": "Insufficient marketplace administrator permissions."
                }), 403

            return view_function(*args, **kwargs)

        return decorated_view

    return decorator
