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


def check_disabling(doc, method=None):
    """Refuse to disable the last System Manager before Frappe does anything else.

    Runs on ``before_validate``, because Frappe ends the user's sessions during
    ``validate``, and commits when it does.
    """
    if had_system_manager_role(doc) and doc.doctype == "User" and not cint(doc.enabled):
        refuse_if_nobody_stays({doc.name})


def check_merge(doc, method=None, old=None, new=None, merge=False):
    """Refuse to merge the last System Manager into another user.

    Runs on ``before_rename``, because Frappe moves the user's records and commits
    before it deletes the user.
    """
    if merge and had_system_manager_role(doc, before=doc):
        refuse_if_nobody_stays({doc.name})


def note_change(doc, method=None):
    """Mark a save that can take a System Manager away, for the check after it.

    Only such a save is checked, so that a site that already has no System Manager
    can still be migrated and given a new one.
    """
    doc.flags.system_manager_savepoint = None
    if (
        had_system_manager_role(doc)
        or get_taken_role_rows(doc)
        # It replaces the roles of its users without running their hooks.
        or (doc.doctype == "User Type" and lock_system_managers())
    ):
        # Refuse what already shows, because Frappe also commits when it ends the
        # sessions of a user who loses access to the desk. The roles are final here.
        refuse_if_nobody_stays(get_leaving_system_managers(doc))
        set_savepoint(doc)


def refuse_if_nobody_stays(leaving):
    if not leaving:
        return

    with explain_deadlock():
        is_locked_out = is_block_enabled(for_update=True) and not (
            lock_system_managers() - leaving
        )
    if is_locked_out:
        throw_no_system_manager()


def get_leaving_system_managers(doc):
    """Return the users that this save takes the System Manager role from, or disables."""
    leaving = set()
    if (
        doc.doctype == "User"
        and had_system_manager_role(doc)
        # `cint`, because a request can send "0", which Frappe stores as 0.
        and not (cint(doc.enabled) and has_system_manager_row(doc))
    ):
        leaving.add(doc.name)

    if row_names := get_taken_role_rows(doc):
        leaving.update(
            frappe.get_all(
                "Has Role",
                filters={
                    "name": ["in", row_names],
                    "parenttype": "User",
                    "role": "System Manager",
                },
                pluck="parent",
            )
        )
    return leaving


def note_deletion(doc, method=None):
    set_savepoint(doc)


def set_savepoint(doc):
    # A name of its own, because saving one document can save another.
    doc.flags.system_manager_savepoint = f"system_manager_{frappe.generate_hash()}"
    frappe.db.savepoint(doc.flags.system_manager_savepoint)


def had_system_manager_role(doc, before=None):
    before = before or doc.get_doc_before_save()
    if not before:
        return False

    if doc.doctype == "User":
        return bool(before.enabled) and has_system_manager_row(before)

    return doc.doctype == "Has Role" and before.role == "System Manager"


def has_system_manager_row(user):
    # A request can send one row twice. Frappe saves the rows in order, so the last wins.
    roles = {row.name or row.idx: row.role for row in user.roles}
    return "System Manager" in roles.values()


def get_taken_role_rows(doc):
    """Return the names of role rows that the save takes from another document.

    Frappe moves such a row to the saved document without running the row's own hooks.
    Many doctypes have a table of roles, so this runs for each of them.
    """
    before = doc.get_doc_before_save()
    if not before:
        return []

    taken = []
    for field in get_role_tables(doc):
        own_rows = {row.name for row in before.get(field) or []}
        taken += [
            row.name
            for row in doc.get(field) or []
            if not row.is_new() and row.name not in own_rows
        ]
    return taken


def get_role_tables(doc):
    return [
        table.fieldname
        for table in doc.meta.get_table_fields()
        if table.options == "Has Role"
    ]


def require_system_manager(doc, method=None):
    """Undo the change when the block is on and no enabled System Manager is left.

    Runs after the change is written, so it covers disabling, deleting or merging the
    user, taking the role away in any way, and a Role Profile that does either.
    """
    savepoint = doc.flags.system_manager_savepoint
    if not savepoint:
        return

    with explain_deadlock():
        is_locked_out = is_block_enabled(for_update=True) and not lock_system_managers()

    if is_locked_out:
        # Some callers, such as `frappe.client.bulk_update`, go on after an error.
        frappe.db.rollback(save_point=savepoint)
        throw_no_system_manager()


def throw_no_system_manager():
    frappe.throw(
        _(
            "This would leave no enabled System Manager while Administrator login is blocked. Give another user the System Manager role, or turn off Block Administrator Login in System Settings first."
        ),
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
