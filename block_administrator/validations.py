import frappe
from frappe import _
from frappe.utils.user import get_system_managers

from block_administrator.auth import is_block_enabled


def validate_system_settings(doc, method=None):
    """Refuse to turn the block on when no other enabled System Manager exists."""
    # `get`, because the Custom Field is missing until the site is migrated.
    if not doc.get("block_administrator_login"):
        return

    if not doc.has_value_changed("block_administrator_login"):
        return

    if not lock_other_system_managers():
        frappe.throw(
            _(
                "Cannot block Administrator login as no other enabled user has the System Manager role. You would lose all admin access."
            ),
            title=_("System Manager Required"),
        )


def validate_user(doc, method=None):
    """Keep one other enabled System Manager for as long as the block is on.

    Covers disabling the user, taking the role away, and a Role Profile that does either.
    """
    before = doc.get_doc_before_save()
    if before and is_system_manager(before) and not is_system_manager(doc):
        require_another_system_manager(doc.name)


def validate_user_deletion(doc, method=None):
    """Same rule as `validate_user`, for deleting the user or merging it into another."""
    # Frappe disables the user before this runs, so read what is stored.
    if doc.name in get_system_managers(only_name=True):
        require_another_system_manager(doc.name)


def is_system_manager(user):
    return bool(user.enabled) and any(
        row.role == "System Manager" for row in user.roles
    )


def require_another_system_manager(user_name):
    if is_block_enabled(for_update=True) and not lock_other_system_managers(user_name):
        frappe.throw(
            _(
                "{0} is the only enabled System Manager while Administrator login is blocked. Give another user the System Manager role, or turn off Block Administrator Login in System Settings first."
            ).format(frappe.bold(user_name)),
            title=_("System Manager Required"),
        )


def lock_other_system_managers(user_name=None):
    """Return the other enabled System Managers, locked until this request commits.

    Without the lock, two of them disabled at the same moment each count on the other.
    """
    return frappe.qb.get_query(
        "User",
        fields=["name"],
        filters={
            "enabled": 1,
            "name": ["not in", [*frappe.STANDARD_USERS, user_name or ""]],
            "roles.role": "System Manager",
        },
        for_update=True,
    ).run(pluck="name")
