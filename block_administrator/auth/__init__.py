from itertools import takewhile

import frappe
from frappe import _
from frappe.auth import get_login_attempt_tracker
from frappe.utils import cint, now_datetime


def validate_login(login_manager):
    """Refuse every new session for Administrator while the block is on.

    Runs on ``on_login``, which every login method reaches before the session is created.
    """
    if login_manager.user != "Administrator" or not is_block_enabled():
        return

    if is_password_login():
        fail_like_a_wrong_password(login_manager)

    frappe.throw(blocked_message(), frappe.AuthenticationError)


def refuse_two_factor_prompt():
    """Refuse a password login that Frappe has paused to ask for a verification code.

    ``on_login`` runs only after that code. ``before_request`` runs right after Frappe has
    handled the login request, so the prompt is never sent.
    """
    login_manager = getattr(frappe.local, "login_manager", None)
    if (
        login_manager
        and login_manager.user == "Administrator"
        and is_password_login()
        and is_block_enabled()
    ):
        for key in ("verification", "tmp_id"):
            frappe.local.response.pop(key, None)
        # A login that fails earlier never gets this far, and Frappe replies differently
        # when it finds one: it also clears the cookies.
        del frappe.local.login_manager
        fail_like_a_wrong_password(login_manager)


def is_password_login():
    # The same test that Frappe's LoginManager uses.
    request = getattr(frappe.local, "request", None)
    return frappe.form_dict.get("cmd") == "login" or (
        bool(request) and request.path == "/api/method/login"
    )


def fail_like_a_wrong_password(login_manager):
    """Reply as to any failed login, and keep the reason in the Activity Log.

    Frappe 15 has no hook before the password check, so only this keeps the reply the same
    whatever password was sent.
    """
    count_failed_attempt(login_manager.user)
    try:
        login_manager.fail(blocked_message(), user=login_manager.user)
    except frappe.AuthenticationError:
        frappe.local.response["message"] = "Invalid login credentials"
        raise


def count_failed_attempt(user_name):
    """Count the login as a failed one for Frappe's own limit.

    Frappe resets both counts before ``on_login``, so put them back from the Activity Log
    first. The limit then works the same whatever password was sent.
    """
    for key, column in (
        (user_name, "user"),
        (frappe.local.request_ip, "ip_address"),
    ):
        tracker = get_login_attempt_tracker(key, raise_locked_exception=False)
        logins = frappe.get_all(
            "Activity Log",
            filters={
                column: key,
                "operation": "Login",
                "creation": [">", now_datetime() - tracker.lock_interval],
            },
            fields=["status", "creation"],
            order_by="creation desc",
        )
        # A login that went through has reset the count, so stop there.
        failed = list(takewhile(lambda login: login.status == "Failed", logins))
        if failed:
            tracker.login_failed_time = failed[-1].creation
            tracker.login_failed_count = len(failed)
        tracker.add_failure_attempt()


def is_block_enabled(for_update=False):
    # The setting is a Custom Field, so it is missing until the site is migrated.
    if not frappe.get_meta("System Settings").has_field("block_administrator_login"):
        return False

    value = frappe.qb.get_query(
        "Singles",
        fields=["value"],
        filters={"doctype": "System Settings", "field": "block_administrator_login"},
        for_update=for_update,
    ).run(pluck=True)
    return bool(value and cint(value[0]))


def blocked_message():
    return _("Administrator login is disabled. Please contact your System Manager.")
