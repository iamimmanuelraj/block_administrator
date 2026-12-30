import frappe
from frappe import _
from frappe.auth import get_login_attempt_tracker
from frappe.core.doctype.user.user import User


def reject_password_login(login_manager):
    """Refuse a password login as Administrator while the block is on.

    Runs on ``before_login``, so the reply is the same whatever password was sent,
    and the attempt is kept in the Activity Log as a failed login.
    """
    user_name = frappe.form_dict.get("usr")
    # A JSON body can hold any type. Frappe rejects those itself.
    if not isinstance(user_name, str) or not is_block_enabled():
        return

    user = User.find_by_credentials(user_name, "", validate_password=False)
    if user and user.name == "Administrator":
        count_failed_attempt(user.name)
        message = blocked_message()
        frappe.msgprint(message)
        login_manager.fail(message, user=user.name)


def count_failed_attempt(user_name):
    """Apply Frappe's own limit on failed logins, which runs after `before_login`.

    The tracker raises once the user or the address is locked, so nothing more is logged.
    """
    trackers = [
        get_login_attempt_tracker(key) for key in (frappe.local.request_ip, user_name)
    ]
    for tracker in trackers:
        tracker.add_failure_attempt()


def validate_login(login_manager):
    """Refuse every other new session for Administrator while the block is on.

    Runs on ``on_login``, which email links, social login, LDAP, password resets and
    ``bench browse`` also reach, before the session is created.
    """
    if login_manager.user == "Administrator" and is_block_enabled():
        frappe.throw(blocked_message(), frappe.AuthenticationError)


def is_block_enabled(for_update=False):
    # The setting is a Custom Field, so it is missing until the site is migrated.
    if not frappe.get_meta("System Settings").has_field("block_administrator_login"):
        return False
    return bool(
        frappe.db.get_single_value(
            "System Settings", "block_administrator_login", for_update=for_update
        )
    )


def blocked_message():
    return _("Administrator login is disabled. Please contact your System Manager.")
