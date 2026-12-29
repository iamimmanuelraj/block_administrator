from unittest.mock import patch

import frappe
from frappe.client import bulk_update
from frappe.core.doctype.user.user import User
from frappe.tests import IntegrationTestCase
from frappe.utils import now
from frappe.utils.user import get_system_managers

from block_administrator.auth import is_block_enabled
from block_administrator.install import after_install, before_uninstall

FIRST = "guard.first@example.com"
SECOND = "guard.second@example.com"
SUBMITTABLE = "Guard Test Submittable"


class TestLockoutGuard(IntegrationTestCase):
    """While the block is on, one other enabled System Manager has to remain."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Not in a test, because MariaDB commits when it creates a table.
        frappe.get_doc(
            {
                "doctype": "DocType",
                "name": SUBMITTABLE,
                "module": "Core",
                "custom": 1,
                "is_submittable": 1,
                "fields": [
                    {
                        "fieldname": "roles",
                        "fieldtype": "Table",
                        "options": "Has Role",
                        "allow_on_submit": 1,
                    }
                ],
                "permissions": [{"role": "System Manager", "read": 1, "submit": 1}],
            }
        ).insert()
        frappe.db.commit()

    @classmethod
    def tearDownClass(cls):
        frappe.delete_doc("DocType", SUBMITTABLE, force=True)
        frappe.db.commit()
        super().tearDownClass()

    def setUp(self):
        for user_name in get_system_managers(only_name=True):
            frappe.db.set_value("User", user_name, "enabled", 0)
        make_system_manager(FIRST)
        frappe.db.set_single_value("System Settings", "block_administrator_login", 1)

    def tearDown(self):
        frappe.db.rollback()
        frappe.clear_cache()

    def test_last_system_manager_cannot_be_disabled(self):
        user = frappe.get_doc("User", FIRST)
        user.enabled = 0

        self.assertRaises(frappe.ValidationError, user.save)

    def test_last_system_manager_cannot_be_disabled_with_text(self):
        # A REST request can send "0" for a checkbox.
        user = frappe.get_doc("User", FIRST)
        user.enabled = "0"

        self.assertRaises(frappe.ValidationError, user.save)

    def test_last_role_row_cannot_be_changed_on_its_own(self):
        for change in ({"role": "Translator"}, {"parent": "Guest"}):
            with self.subTest(change=change):
                row = get_role_row(FIRST)
                row.update(change)
                self.assertRaises(frappe.ValidationError, row.save)

    def test_last_role_row_cannot_be_deleted_on_its_own(self):
        row = get_role_row(FIRST)

        self.assertRaises(
            frappe.ValidationError, frappe.delete_doc, "Has Role", row.name
        )

    def test_last_role_row_cannot_be_taken_by_another_document(self):
        row = {"name": get_role_row(FIRST).name, "role": "System Manager"}
        disabled_user = make_user(SECOND, "Translator")
        disabled_user.enabled = 0
        disabled_user.save()
        profile = frappe.get_doc(
            {"doctype": "Role Profile", "role_profile": "Guard Test Profile"}
        ).insert()

        for doc in (disabled_user, profile):
            with self.subTest(doctype=doc.doctype):
                doc.reload()
                doc.set("roles", [row])
                self.assertRaises(frappe.ValidationError, doc.save)

    def test_refused_change_is_undone_when_the_caller_goes_on(self):
        change = {"doctype": "User", "docname": FIRST, "enabled": 0}
        result = bulk_update(frappe.as_json([change]))

        self.assertEqual(len(result["failed_docs"]), 1)
        self.assertEqual(get_system_managers(only_name=True), [FIRST])
        self.assertTrue(frappe.db.get_value("Notification Settings", FIRST, "enabled"))

    def test_last_role_row_cannot_be_sent_twice(self):
        # Frappe saves the rows in order, so the second one replaces the role.
        name = get_role_row(FIRST).name
        user = frappe.get_doc("User", FIRST)
        user.set(
            "roles",
            [
                {"name": name, "role": "System Manager"},
                {"name": name, "role": "Translator"},
            ],
        )

        self.assertRaises(frappe.ValidationError, user.save)

    def test_last_system_manager_cannot_be_merged_into_another_user(self):
        make_user(SECOND, "Translator")
        todo = frappe.get_doc(
            {"doctype": "ToDo", "description": "Guard test", "allocated_to": FIRST}
        ).insert()

        with self.assertRaises(frappe.ValidationError):
            frappe.rename_doc("User", FIRST, SECOND, merge=True, force=True)
        self.assertEqual(todo.db_get("allocated_to"), FIRST)

    def test_one_document_cannot_take_the_role_rows_of_every_system_manager(self):
        make_system_manager(SECOND)
        profile = frappe.get_doc(
            {"doctype": "Role Profile", "role_profile": "Guard Test Profile"}
        ).insert()
        profile.reload()
        profile.set(
            "roles",
            [
                {"name": get_role_row(user_name).name, "role": "System Manager"}
                for user_name in (FIRST, SECOND)
            ],
        )

        self.assertRaises(frappe.ValidationError, profile.save)

    def test_a_site_without_a_system_manager_can_get_one_again(self):
        frappe.db.set_value("User", FIRST, "enabled", 0)
        make_user(SECOND, "Translator").add_roles("System Manager")

        self.assertEqual(get_system_managers(only_name=True), [SECOND])

    def test_last_system_manager_cannot_lose_the_role_through_a_user_type(self):
        for role in ("System Manager", None):
            with self.subTest(role=role):
                user_type = frappe.new_doc("User Type")
                user_type.update({"name": f"Guard Test Type {role}", "role": role})
                user_type.db_insert()
                frappe.db.set_value("User", FIRST, "user_type", user_type.name)
                user_type.reload()
                user_type.role = "Translator"
                user_type.flags.ignore_mandatory = True
                user_type.flags.ignore_links = True

                self.assertRaises(frappe.ValidationError, user_type.save)
                self.assertEqual(get_role_row(FIRST).role, "System Manager")

    def test_last_system_manager_can_get_the_role_from_a_role_profile(self):
        profile = frappe.get_doc(
            {
                "doctype": "Role Profile",
                "role_profile": "Guard Test Profile",
                "roles": [{"role": "System Manager"}],
            }
        ).insert()
        user = frappe.get_doc("User", FIRST)
        user.set("roles", [])
        user.append("role_profiles", {"role_profile": profile.name})
        user.save()

        self.assertEqual(get_system_managers(only_name=True), [FIRST])

    def test_last_role_row_cannot_be_taken_by_a_submitted_document(self):
        row = {"name": get_role_row(FIRST).name, "role": "System Manager"}
        for change in ("save", "cancel"):
            with self.subTest(change=change):
                doc = frappe.get_doc({"doctype": SUBMITTABLE}).insert()
                doc.submit()
                doc.reload()
                doc.set("roles", [row])
                self.assertRaises(frappe.ValidationError, getattr(doc, change))

    def test_role_rows_of_two_system_managers_can_be_changed(self):
        make_system_manager(SECOND)
        row = get_role_row(FIRST)
        row.role = "Translator"
        row.save()

        self.assertEqual(get_system_managers(only_name=True), [SECOND])

    def test_last_system_manager_cannot_lose_the_role(self):
        user = frappe.get_doc("User", FIRST)
        user.set("roles", [{"role": "Translator"}])

        self.assertRaises(frappe.ValidationError, user.save)

    def test_last_system_manager_cannot_lose_the_role_through_a_role_profile(self):
        profile = frappe.get_doc(
            {
                "doctype": "Role Profile",
                "role_profile": "Guard Test Profile",
                "roles": [{"role": "Translator"}],
            }
        ).insert()
        user = frappe.get_doc("User", FIRST)
        user.append("role_profiles", {"role_profile": profile.name})

        self.assertRaises(frappe.ValidationError, user.save)

    def test_last_system_manager_cannot_lose_the_role_while_logged_in(self):
        # Frappe commits when it ends the sessions of a user who loses access to the desk.
        frappe.db.sql(
            "insert into `tabSessions` (sid, user, sessiondata, lastupdate, status) values ('guard-test', %s, '{}', %s, 'Active')",
            (FIRST, now()),
        )
        user = frappe.get_doc("User", FIRST)
        row = {"name": get_role_row(FIRST).name}
        for roles in (
            [],
            [row | {"role": "System Manager"}, row | {"role": "Translator"}],
        ):
            with (
                self.subTest(roles=roles),
                patch.object(frappe.db, "commit") as commit,
            ):
                user.reload()
                user.set("roles", roles)
                user.new_password = frappe.generate_hash()
                user.logout_all_sessions = 1
                self.assertRaises(frappe.ValidationError, user.save)
                commit.assert_not_called()

    def test_last_system_manager_cannot_be_deleted(self):
        self.assertRaises(
            frappe.ValidationError, frappe.delete_doc, "User", FIRST, force=True
        )

    def test_deleting_the_last_system_manager_stops_before_the_sessions_end(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        frappe.set_user(FIRST)
        with patch.object(User, "on_trash") as on_trash:
            self.assertRaises(
                frappe.ValidationError, frappe.delete_doc, "User", FIRST, force=True
            )
        on_trash.assert_not_called()

    def test_other_permissions_on_users_stay_as_they_are(self):
        make_user(SECOND, "Translator")
        self.addCleanup(frappe.set_user, frappe.session.user)
        frappe.set_user(FIRST)
        for user_name, is_allowed in ((SECOND, True), ("Administrator", False)):
            for ptype in ("read", "write", "delete"):
                with self.subTest(user_name=user_name, ptype=ptype):
                    user = frappe.get_doc("User", user_name)
                    self.assertEqual(user.has_permission(ptype), is_allowed)

    def test_one_of_two_system_managers_can_be_disabled(self):
        make_system_manager(SECOND)
        user = frappe.get_doc("User", FIRST)
        user.enabled = 0
        user.save()

        self.assertEqual(get_system_managers(only_name=True), [SECOND])

    def test_last_system_manager_can_be_edited(self):
        user = frappe.get_doc("User", FIRST)
        user.first_name = "Renamed"
        user.save()

    def test_nothing_is_refused_when_the_block_is_off(self):
        frappe.db.set_single_value("System Settings", "block_administrator_login", 0)
        user = frappe.get_doc("User", FIRST)
        user.enabled = 0
        user.save()

    def test_other_users_can_be_disabled(self):
        user = make_user(SECOND, "Translator")
        user.enabled = 0
        user.save()

    def test_system_settings_can_be_saved_before_the_setting_exists(self):
        remove_setting()
        settings = frappe.get_doc("System Settings")
        settings.update({"language": "en", "time_zone": "Asia/Kolkata"})
        settings.save()

    def test_uninstall_removes_the_setting_and_its_value(self):
        before_uninstall()

        self.assertFalse(
            frappe.get_meta("System Settings").has_field("block_administrator_login")
        )
        self.assertFalse(
            frappe.db.sql(
                "select 1 from tabSingles where field='block_administrator_login'"
            )
        )
        self.assertFalse(frappe.db.get_default("block_administrator_login"))

    def test_migrate_turns_the_block_off_when_no_system_manager_is_left(self):
        frappe.db.set_value("User", FIRST, "enabled", 0)
        after_install()

        self.assertFalse(is_block_enabled())

    def test_migrate_keeps_the_block_when_a_system_manager_is_left(self):
        after_install()

        self.assertTrue(is_block_enabled())

    def test_migrate_puts_a_deleted_setting_back(self):
        remove_setting()
        after_install()

        self.assertTrue(
            frappe.get_meta("System Settings").has_field("block_administrator_login")
        )


def get_role_row(user_name):
    return frappe.get_doc(
        "Has Role",
        {"parenttype": "User", "parent": user_name, "role": "System Manager"},
    )


def remove_setting():
    before_uninstall()


def make_system_manager(email):
    return make_user(email, "System Manager")


def make_user(email, role):
    return frappe.get_doc(
        {
            "doctype": "User",
            "email": email,
            "first_name": email.split("@")[0],
            "send_welcome_email": 0,
            "roles": [{"role": role}],
        }
    ).insert()
