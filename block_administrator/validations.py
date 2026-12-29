from contextlib import contextmanager

import frappe
from frappe import _
from frappe.utils import cint

from block_administrator.auth import is_block_enabled


def validate_system_settings(doc, method=None):
    """Refuse to turn the block on when no other enabled System Manager exists."""
    # `get`, because the Custom Field is missing until the site is migrated.
    if not cint(doc.get("block_administrator_login")):
        return

    if not doc.has_value_changed("block_administrator_login"):
        return

    with explain_deadlock():
        system_managers = lock_system_managers()

    if not system_managers:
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
    require_another_system_manager(doc.name)


def validate_role_row(doc, method=None):
    """Same rule, for a request that changes the user's role row and not the user."""
    before = doc.get_doc_before_save()
    if before and is_system_manager_row(before) and not is_same_row(before, doc):
        require_another_system_manager(before.parent)


def validate_role_row_deletion(doc, method=None):
    """Same rule, for a request that deletes the user's role row."""
    if is_system_manager_row(doc):
        require_another_system_manager(doc.parent)


def validate_taken_role_rows(doc, method=None):
    """Same rule, for a save that takes the role row of another user by its name.

    Frappe moves such a row to the saved document without running the row's own hooks.
    Many doctypes have a table of roles, so this runs for each of them.
    """
    row_names = [
        row.name
        for table in doc.meta.get_table_fields()
        if table.options == "Has Role"
        for row in doc.get(table.fieldname) or []
        if row.name
    ]
    if not row_names:
        return

    owners = frappe.get_all(
        "Has Role",
        filters={
            "name": ["in", row_names],
            "parenttype": "User",
            "role": "System Manager",
        },
        pluck="parent",
    )
    for user_name in owners:
        if (doc.doctype, doc.name) != ("User", user_name):
            require_another_system_manager(user_name)


def is_system_manager(user):
    # `cint`, because a request can send "0", which Frappe stores as 0.
    return bool(cint(user.enabled)) and any(
        row.role == "System Manager" for row in user.roles
    )


def is_system_manager_row(row):
    return row.parenttype == "User" and row.role == "System Manager"


def is_same_row(before, after):
    fields = ("role", "parent", "parenttype", "parentfield")
    return all(before.get(field) == after.get(field) for field in fields)


def require_another_system_manager(user_name):
    """Refuse the change when this user is the only enabled System Manager stored."""
    with explain_deadlock():
        is_last = is_block_enabled(for_update=True) and (
            lock_system_managers() == {user_name}
        )

    if is_last:
        frappe.throw(
            _(
                "{0} is the only enabled System Manager while Administrator login is blocked. Give another user the System Manager role, or turn off Block Administrator Login in System Settings first."
            ).format(frappe.bold(user_name)),
            title=_("System Manager Required"),
        )


def lock_system_managers():
    """Return the enabled System Managers other than Administrator, locked until commit.

    Without the lock, two of them disabled at the same moment each count on the other.
    """
    names = frappe.qb.get_query(
        "User",
        fields=["name"],
        filters={
            "enabled": 1,
            "name": ["not in", frappe.STANDARD_USERS],
            "roles.role": "System Manager",
        },
        for_update=True,
    ).run(pluck="name")
    return set(names)


@contextmanager
def explain_deadlock():
    """Say in plain words why the database refused one of two changes made at once.

    Frappe locks each user before these checks run, so two such changes can wait on each
    other. The database then undoes one of them, and the last System Manager stays.
    """
    try:
        yield
    except frappe.QueryDeadlockError as error:
        # Keep the type, because the transaction is already rolled back.
        frappe.throw(
            _(
                "Another change to a System Manager was saved at the same moment, so this one was not saved. Please try again."
            ),
            exc=type(error),
        )
