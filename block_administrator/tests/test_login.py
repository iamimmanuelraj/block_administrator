from unittest.mock import patch

import frappe
from frappe.auth import CookieManager, LoginAttemptTracker, LoginManager
from frappe.core.doctype.activity_log.activity_log import add_authentication_log
from frappe.tests.utils import FrappeTestCase
from frappe.utils import set_request
from frappe.utils.password import update_password

from block_administrator.auth import refuse_two_factor_prompt

PASSWORD = "block-administrator-test-pw"


class TestLogin(FrappeTestCase):
    """Run Frappe's own login code, so the hooks fire as they do on a live site."""

    def setUp(self):
        # Frappe commits a failed login, so keep what the tests change and put it back.
        self.password_row = frappe.db.sql(
            "select password from `__Auth` where doctype='User' and name='Administrator' and fieldname='password'"
        )
        update_password("Administrator", PASSWORD)
        self.settings = {
            field: frappe.db.get_single_value("System Settings", field)
            for field in (
                "block_administrator_login",
                "allow_login_using_user_name",
                "allow_consecutive_login_attempts",
            )
        }
        reset_attempts()
        set_block(1)

    def tearDown(self):
        reset_attempts()
        frappe.db.set_single_value("System Settings", self.settings)
        if self.password_row:
            frappe.db.sql(
                "update `__Auth` set password=%s where doctype='User' and name='Administrator' and fieldname='password'",
                self.password_row[0],
            )
        frappe.set_user("Administrator")
        frappe.db.commit()

    def test_reply_is_the_same_for_a_right_and_a_wrong_password(self):
        right = self.assert_login_refused("Administrator", PASSWORD)
        wrong = self.assert_login_refused("Administrator", "wrong")

        self.assertEqual(right, wrong)

    def test_other_spellings_are_refused(self):
        for user_name in ("administrator", " ADMINISTRATOR "):
            with self.subTest(user_name=user_name):
                self.assert_login_refused(user_name, PASSWORD)

    def test_login_by_username_is_refused(self):
        frappe.db.set_single_value("System Settings", "allow_login_using_user_name", 1)
        user_name = frappe.db.get_value("User", "Administrator", "username")

        self.assert_login_refused(user_name, PASSWORD)

    def test_refused_login_is_logged_with_the_reason(self):
        filters = {"user": "Administrator", "operation": "Login", "status": "Failed"}
        before = frappe.db.count("Activity Log", filters)

        self.assert_login_refused("Administrator", PASSWORD)

        self.assertEqual(frappe.db.count("Activity Log", filters), before + 1)
        self.assertIn(
            "Administrator login is disabled",
            frappe.get_last_doc("Activity Log", filters).subject,
        )

    def test_the_limit_on_failed_logins_works_for_any_password(self):
        frappe.db.set_single_value(
            "System Settings", "allow_consecutive_login_attempts", 2
        )
        # Frappe locks after the limit is passed, so the third one still counts.
        for passwords in (["wrong"] * 3, ["wrong", PASSWORD, "wrong"], [PASSWORD] * 3):
            with self.subTest(passwords=passwords):
                reset_attempts()
                for password in passwords:
                    self.assert_login_refused("Administrator", password)

                with self.assertRaises(frappe.SecurityException):
                    login("Administrator", "wrong")

    def test_a_login_that_went_through_still_resets_the_limit(self):
        for _attempt in range(2):
            self.assert_login_refused("nobody@example.com", "wrong")
        add_authentication_log("Test", "someone@example.com")
        self.assert_login_refused("Administrator", PASSWORD)

        self.assertEqual(LoginAttemptTracker("127.0.0.1").login_failed_count, 1)

    def test_two_factor_prompt_is_not_sent(self):
        start_two_factor_login()
        self.assertIn("tmp_id", frappe.local.response)

        with self.assertRaises(frappe.AuthenticationError):
            refuse_two_factor_prompt()
        self.assertEqual(
            frappe.local.response, {"message": "Invalid login credentials"}
        )

    def test_two_factor_prompt_is_left_alone_when_the_block_is_off(self):
        set_block(0)
        start_two_factor_login()
        refuse_two_factor_prompt()

        self.assertIn("tmp_id", frappe.local.response)

    def test_other_login_methods_are_refused(self):
        # Email links, social login and `bench browse` all call `login_as`.
        start_request("/")
        login_manager = LoginManager()

        with self.assertRaises(frappe.AuthenticationError):
            login_manager.login_as("Administrator")

    def test_administrator_can_log_in_when_the_block_is_off(self):
        set_block(0)

        self.assertEqual(login("Administrator", PASSWORD).user, "Administrator")

    def assert_login_refused(self, user_name, password):
        with self.assertRaises(frappe.AuthenticationError):
            login(user_name, password)
        return frappe.local.response["message"]


def reset_attempts():
    for key in ("Administrator", "127.0.0.1"):
        LoginAttemptTracker(key).add_success_attempt()
    frappe.db.delete(
        "Activity Log",
        {"ip_address": "127.0.0.1", "operation": "Login"},
    )


def set_block(value):
    frappe.db.set_single_value("System Settings", "block_administrator_login", value)


def start_request(path, **form):
    set_request(method="POST", path=path)
    frappe.local.request_ip = "127.0.0.1"
    frappe.local.form_dict = frappe._dict(form)
    frappe.local.response = frappe._dict()
    frappe.local.cookie_manager = CookieManager()


def start_two_factor_login():
    with (
        patch("frappe.auth.should_run_2fa", return_value=True),
        patch("frappe.twofactor.two_factor_is_enabled_for_", return_value=True),
        patch("frappe.twofactor.get_verification_obj", return_value={}),
    ):
        login("Administrator", PASSWORD)


def login(user_name, password):
    start_request("/api/method/login", usr=user_name, pwd=password)
    frappe.local.login_manager = LoginManager()
    return frappe.local.login_manager
