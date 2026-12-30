from block_administrator.validations import (
    had_system_manager_role,
    refuse_if_nobody_stays,
)


def check_user_permission(doc, ptype=None, user=None, debug=False):
    """Refuse to delete the last System Manager before Frappe logs that user out.

    Frappe ends the sessions and commits before it calls ``on_trash``, and Frappe 15 has
    removed the password by then. Frappe doesn't ask for permission when Administrator
    deletes a user, and then only ``on_trash`` is left.
    """
    if ptype == "delete" and had_system_manager_role(doc, before=doc):
        refuse_if_nobody_stays({doc.name})
    # Return nothing, because Frappe 15 takes True as an answer and skips other checks.
