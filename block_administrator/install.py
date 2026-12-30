import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils.user import get_system_managers

from block_administrator.auth import is_block_enabled

# Anchor fields for placing the checkbox in the System Settings form, in order
# of preference. `insert_after` is only a *placement hint* - the field itself
# and the login-blocking logic never depend on any of these. If
# `disable_user_pass_login` is ever removed/renamed in a future Frappe version,
# we fall back to another field in the same area, and finally to "append",
# which is a special value that always works (field is added at the end of the
# form).
ANCHOR_FIELDS = (
    "disable_user_pass_login",
    "login_methods_section",
    "deny_multiple_sessions",
    "session_expiry",
)


def get_custom_fields():
    """Return the custom field definitions with a resolved `insert_after`.

    The anchor is resolved against the live System Settings metadata at call
    time (install / migrate / patch), so it never points to a field that does
    not exist. Even in the worst case - every anchor field gone - the field is
    still created and rendered at the end of the form, and the login blocking
    keeps working.
    """
    meta = frappe.get_meta("System Settings")
    insert_after = next(
        (field for field in ANCHOR_FIELDS if meta.has_field(field)), "append"
    )

    return {
        "System Settings": [
            {
                "fieldname": "block_administrator_login",
                "label": "Block Administrator Login",
                "fieldtype": "Check",
                "insert_after": insert_after,
                "default": 0,
                "description": "Stops the built-in Administrator account from starting a new session, by password or any other login method. Sessions that are already open and API keys keep working.",
            },
        ]
    }


def after_install():
    create_custom_fields(get_custom_fields())
    turn_off_unsafe_block()


def turn_off_unsafe_block():
    """Turn the block off when no other enabled System Manager is left.

    The value outlives the field, so a field that comes back can bring an old block with it.
    """
    if is_block_enabled() and not get_system_managers(only_name=True):
        frappe.db.set_single_value("System Settings", "block_administrator_login", 0)
        print(
            "Block Administrator Login was turned off, because no other enabled user is a System Manager."
        )


def before_uninstall():
    """Remove the setting, so it can't stay ticked on a site where nothing enforces it."""
    for doctype, fields in get_custom_fields().items():
        for field in fields:
            frappe.db.delete(
                "Custom Field", {"dt": doctype, "fieldname": field["fieldname"]}
            )
            frappe.db.delete(
                "Singles", {"doctype": doctype, "field": field["fieldname"]}
            )
            # System Settings keeps a copy of each of its values here.
            frappe.defaults.clear_default(field["fieldname"])
        frappe.clear_cache(doctype=doctype)
