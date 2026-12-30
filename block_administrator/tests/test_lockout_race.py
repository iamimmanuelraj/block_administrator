from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils.user import get_system_managers

from block_administrator.auth import is_block_enabled
from block_administrator.tests.test_lockout_guard import (
    FIRST,
    SECOND,
    make_system_manager,
)

ROUNDS = 3


class TestLockoutRace(IntegrationTestCase):
    """Make two changes at the same moment, each on a database connection of its own."""

    def setUp(self):
        if frappe.db.db_type == "sqlite":
            self.skipTest("SQLite lets only one connection write at a time")

        # Other connections see only what is committed, so put everything back after.
        self.other_managers = get_system_managers(only_name=True)
        self.settings = {
            field: frappe.db.get_single_value("System Settings", field)
            for field in ("block_administrator_login", "language", "time_zone")
        }
        frappe.db.set_single_value(
            "System Settings",
            {"language": "en", "time_zone": "Asia/Kolkata"},
        )
        set_enabled(self.other_managers, 0)
        for user_name in (FIRST, SECOND):
            make_system_manager(user_name)
        frappe.db.commit()

    def tearDown(self):
        frappe.db.rollback()
        frappe.db.set_single_value("System Settings", self.settings)
        set_enabled(self.other_managers, 1)
        for user_name in (FIRST, SECOND):
            frappe.delete_doc("User", user_name, force=True)
        frappe.db.commit()
        frappe.clear_cache()

    def test_two_system_managers_disabled_together(self):
        for _round in range(ROUNDS):
            self.start_round(enabled=(FIRST, SECOND), block=1)
            run_together(lambda: disable(FIRST), lambda: disable(SECOND))
            self.assert_not_locked_out()

    def test_block_turned_on_while_the_last_system_manager_is_disabled(self):
        for _round in range(ROUNDS):
            self.start_round(enabled=(FIRST,), block=0)
            run_together(turn_block_on, lambda: disable(FIRST))
            self.assert_not_locked_out()

    def start_round(self, enabled, block):
        set_enabled((FIRST, SECOND), 0)
        set_enabled(enabled, 1)
        frappe.db.set_single_value(
            "System Settings", "block_administrator_login", block
        )
        frappe.db.commit()
        frappe.clear_cache()

    def assert_not_locked_out(self):
        frappe.db.rollback()
        self.assertTrue(get_system_managers(only_name=True) or not is_block_enabled())


def run_together(*changes):
    site = frappe.local.site
    barrier = Barrier(len(changes))

    def run(change):
        frappe.init(site)
        frappe.connect()
        try:
            barrier.wait()
            change()
            frappe.db.commit()
        except frappe.ValidationError, frappe.QueryDeadlockError:
            frappe.db.rollback()
        finally:
            frappe.destroy()

    with ThreadPoolExecutor(len(changes)) as pool:
        # `list` raises whatever else went wrong in a thread.
        list(pool.map(run, changes))


def set_enabled(user_names, value):
    for user_name in user_names:
        frappe.db.set_value("User", user_name, "enabled", value)


def disable(user_name):
    user = frappe.get_doc("User", user_name)
    user.enabled = 0
    user.save()


def turn_block_on():
    settings = frappe.get_doc("System Settings")
    settings.block_administrator_login = 1
    settings.save()
