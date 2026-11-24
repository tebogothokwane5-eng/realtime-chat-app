import unittest
from contextlib import contextmanager
from unittest.mock import patch

from app.auth_service import AuthenticatedAdmin, authenticate_admin


class FakeCursor:
    def __init__(self, result_sets):
        self.result_sets = list(result_sets)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params=None):
        self.last_query = query
        self.last_params = params

    def fetchall(self):
        if not self.result_sets:
            raise AssertionError("Unexpected database fetch.")
        return self.result_sets.pop(0)


class FakeConnection:
    def __init__(self, result_sets):
        self.fake_cursor = FakeCursor(result_sets)

    def cursor(self):
        return self.fake_cursor


class AuthenticateAdminValidationTests(unittest.TestCase):

    def authenticate_with_rows(self, user_row, roles, permissions):
        connection = FakeConnection([
            [user_row],
            [(role,) for role in roles],
            [(permission,) for permission in permissions],
        ])

        @contextmanager
        def fake_readonly_connection():
            yield connection

        with patch(
            "app.auth_service.get_readonly_connection",
            side_effect=fake_readonly_connection,
        ), patch(
            "app.auth_service.check_password_hash",
            return_value=True,
        ):
            return authenticate_admin(
                "candy_platform_admin",
                "test-password",
            )

    def valid_user_row(self):
        return (
            8,
            "candy_platform_admin",
            "mock-password-hash",
            5,
            True,
        )

    def test_valid_database_identity_is_accepted(self):
        identity = self.authenticate_with_rows(
            self.valid_user_row(),
            ["super_admin"],
            ["admins.manage"],
        )
        self.assertIsInstance(identity, AuthenticatedAdmin)
        self.assertEqual(identity.user_id, 8)
        self.assertEqual(identity.admin_id, 5)

    def test_invalid_user_id_is_rejected(self):
        row = (0, "candy_platform_admin", "hash", 5, True)
        self.assertIsNone(
            self.authenticate_with_rows(
                row, ["super_admin"], ["admins.manage"]
            )
        )

    def test_invalid_admin_id_is_rejected(self):
        row = (8, "candy_platform_admin", "hash", True, True)
        self.assertIsNone(
            self.authenticate_with_rows(
                row, ["super_admin"], ["admins.manage"]
            )
        )

    def test_noncanonical_stored_username_is_rejected(self):
        row = (8, " candy_platform_admin", "hash", 5, True)
        self.assertIsNone(
            self.authenticate_with_rows(
                row, ["super_admin"], ["admins.manage"]
            )
        )

    def test_malformed_role_is_rejected(self):
        self.assertIsNone(
            self.authenticate_with_rows(
                self.valid_user_row(), [None], ["admins.manage"]
            )
        )

    def test_malformed_permission_is_rejected(self):
        self.assertIsNone(
            self.authenticate_with_rows(
                self.valid_user_row(), ["super_admin"], [None]
            )
        )

    def test_empty_roles_are_rejected(self):
        self.assertIsNone(
            self.authenticate_with_rows(
                self.valid_user_row(), [], ["admins.manage"]
            )
        )

    def test_empty_permissions_are_rejected(self):
        self.assertIsNone(
            self.authenticate_with_rows(
                self.valid_user_row(), ["super_admin"], []
            )
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
