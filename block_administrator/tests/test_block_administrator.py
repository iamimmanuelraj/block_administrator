import frappe
from frappe.apps import get_default_path
from frappe.boot import get_app_data
from frappe.tests import IntegrationTestCase
from frappe.utils.user import get_system_managers

from block_administrator.auth import validate_login
from block_administrator.permissions import has_app_permission
from block_administrator.validations import validate_system_settings


class TestBlockAdministrator(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        # Start with no other System Manager, whatever users the site has.
        for user_name in get_system_managers(only_name=True):
            frappe.db.set_value("User", user_name, "enabled", 0)

    def tearDown(self):
        frappe.db.rollback()
        frappe.clear_cache()
        super().tearDown()

    def make_user(self, email, roles):
        frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": email.split("@")[0].replace(".", " ").title(),
                "send_welcome_email": 0,
                "roles": [{"role": role} for role in roles],
            }
        ).insert(ignore_permissions=True)

    def test_blocks_administrator_login_when_enabled(self):
        frappe.db.set_single_value("System Settings", "block_administrator_login", 1)

        login_manager = frappe._dict(user="Administrator")
        with self.assertRaises(frappe.AuthenticationError):
            validate_login(login_manager)

    def test_allows_administrator_login_when_disabled(self):
        frappe.db.set_single_value("System Settings", "block_administrator_login", 0)

        login_manager = frappe._dict(user="Administrator")
        validate_login(login_manager)

    def test_allows_other_users_when_enabled(self):
        frappe.db.set_single_value("System Settings", "block_administrator_login", 1)

        login_manager = frappe._dict(user="test@example.com")
        validate_login(login_manager)

    def test_rejects_enabling_when_no_other_users(self):
        doc = frappe.get_doc("System Settings")
        doc.block_administrator_login = 1

        with self.assertRaises(frappe.ValidationError):
            validate_system_settings(doc)

    def test_rejects_enabling_when_no_other_system_manager(self):
        self.make_user("tester.no.sm@example.com", ["Translator"])

        doc = frappe.get_doc("System Settings")
        doc.block_administrator_login = 1

        with self.assertRaises(frappe.ValidationError):
            validate_system_settings(doc)

    def test_allows_enabling_when_other_system_manager_exists(self):
        self.make_user("tester.sm@example.com", ["System Manager"])

        doc = frappe.get_doc("System Settings")
        doc.block_administrator_login = 1

        validate_system_settings(doc)

    def test_apps_screen_shows_the_app_only_to_those_who_can_change_the_setting(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        for email, role, is_shown in (
            ("tester.sm@example.com", "System Manager", True),
            ("tester.no.sm@example.com", "Translator", False),
        ):
            frappe.set_user("Administrator")
            self.make_user(email, [role])
            frappe.set_user(email)
            self.assertEqual(has_app_permission(), is_shown)

    def test_the_icon_does_not_change_where_a_login_leads(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        self.make_user("tester.sm@example.com", ["System Manager"])
        frappe.set_user("tester.sm@example.com")

        app = next(a for a in get_app_data() if a["app_name"] == "block_administrator")
        self.assertEqual(app["app_route"], "/desk/system-settings")
        self.assertNotIn("system-settings", get_default_path() or "")

    def test_allows_disabling_always(self):
        doc = frappe.get_doc("System Settings")
        doc.block_administrator_login = 0

        validate_system_settings(doc)
