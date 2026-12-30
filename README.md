<img src="assets/logo.svg" alt="" width="96" height="96">

# Block Administrator

Stop the built-in `Administrator` account on your Frappe site from logging in, with one checkbox in System Settings.

Every Frappe site has an account named `Administrator`, and it can do everything. Attackers know the name, so they only have to guess the password. This app takes that account off the login page and makes sure someone else can still manage the site.

<p align="center">
  <a href="https://youtu.be/oaEC4cS1rHs"><img src="assets/launch-video.jpg" width="720" alt="Watch the Block Administrator launch video (28 seconds)"></a>
  <br>
  More videos: <a href="https://youtu.be/QJxJx1J1BAA">a one-minute demo on Frappe 16 and 15</a> and <a href="https://youtube.com/shorts/Dz9lvsR9Dbc">a vertical teaser</a>
</p>

## Table of contents
- [Features](#features)
- [Requirements](#requirements)
- [Install](#install)
- [Usage](#usage)
- [What is blocked](#what-is-blocked)
- [Lockout protection](#lockout-protection)
- [Update](#update)
- [Uninstall](#uninstall)
- [Frappe Cloud](#frappe-cloud)
- [How it works](#how-it-works)
- [Tests](#tests)
- [Version support](#version-support)
- [Credits](#credits)
- [License](#license)

## Features
- **One checkbox:** the setting sits in System Settings, next to Frappe's own login options.
- **Enforced on the server:** Frappe's own session hooks refuse the login. There is no client script and no monkey patching.
- **Lockout protection:** while the block is on, Frappe can't save a change that leaves no other enabled System Manager.
- **Logged and limited:** refused password logins are kept in the Activity Log and count towards Frappe's limit on failed logins.
- **Clean uninstall:** the setting is removed with the app.

## Requirements
- Frappe 15

For Frappe 16, see [Version support](#version-support).

## Install

On Frappe Cloud, follow [its own steps](#frappe-cloud). On your own server, run these in your bench folder:

1. Get the app:
   ```bash
   bench get-app https://github.com/iamimmanuelraj/block_administrator --branch version-15
   ```
2. Install it on your site:
   ```bash
   bench --site your-site.com install-app block_administrator
   ```
3. On a production server, restart so that the running site loads it:
   ```bash
   bench restart
   ```
4. Check that it is there. The list should include `block_administrator`:
   ```bash
   bench --site your-site.com list-apps
   ```

Nothing is blocked yet. [Usage](#usage) shows how to turn the block on.

## Usage

1. Make sure another enabled user has the **System Manager** role, and that they can log in.
2. Open **System Settings** and go to the **Login** tab.
3. Tick **Block Administrator Login**, right below *Disable Username/Password Login*.
4. Save.

Untick it to let `Administrator` log in again. Both changes take effect at once.

## What is blocked

| Way in as `Administrator` | While the block is on |
|---|---|
| Password | Refused |
| Login link by email, social login, LDAP | Refused |
| `bench browse --user Administrator` | Refused |
| A session that was already open | Keeps working |
| API key and secret of `Administrator` | Keeps working |

- The login page shows the same reply as for any failed password login: "Invalid Login. Try again." The Activity Log has the reason.
- To end open sessions, log `Administrator` out before you turn the block on.
- If `Administrator` has API keys that you don't use, remove them. The block does not cover API keys.
- Hosting tools that log you in as `Administrator` open a session the same way as `bench browse`, so they are refused too. On Frappe Cloud, log in as your own System Manager user instead.

## Lockout protection

You can turn the block on only when another enabled user has the **System Manager** role:

```
Cannot block Administrator login as no other enabled user has the System Manager role. You would lose all admin access.
```

While the block is on, the app also refuses to disable, delete or merge away the last of those users, or to take the role from them. This holds for every change that Frappe saves or deletes as a document: forms, bulk edits, Data Import, Role Profiles and the REST API. Turning the block off is always allowed.

```
This would leave no enabled System Manager while Administrator login is blocked. Give another user the System Manager role, or turn off Block Administrator Login in System Settings first.
```

Each `bench migrate` checks this again. If no other enabled System Manager is left, it turns the block off and says so.

It has two limits:

- **Custom code:** SQL, `frappe.db.set_value`, `db_set` and flags such as `ignore_validate` skip Frappe's checks, this one included. Custom apps and Server Scripts can use them.
- **Whether that user can log in:** the app doesn't know if they still have their password, or if an IP or hour restriction stops them.

If nobody can log in, turn the block off from the server:

```bash
bench --site your-site.com execute frappe.db.set_single_value --args "['System Settings', 'block_administrator_login', 0]"
```

## Update

1. Get the newest version of the app:
   ```bash
   bench update --pull --apps block_administrator
   ```
2. Update your site:
   ```bash
   bench --site your-site.com migrate
   ```
3. On a production server, restart:
   ```bash
   bench restart
   ```

A plain `bench update` does all of this for every app at once. Your setting stays as it is.

## Uninstall

1. Remove the app from your site. Bench makes a backup first and asks you to confirm:
   ```bash
   bench --site your-site.com uninstall-app block_administrator
   ```
   This removes the setting, so `Administrator` can log in again.
2. When no site on the bench uses the app any more, remove it from the bench too:
   ```bash
   bench remove-app block_administrator
   ```
3. On a production server, restart:
   ```bash
   bench restart
   ```

You can install the app again later. The block starts turned off. Frappe itself keeps its usual history, such as the version log and the list of patches that have run.

## Frappe Cloud

**Install on a public site:**
1. Open the **Apps** tab on your site's dashboard.
2. Click **Install App** and choose **Block Administrator**.

**Install on a private bench group:**
1. Open the **Apps** tab of the bench group, click **Add App** and choose **Block Administrator**.
2. Click **Update Available**, select your site, then click **Deploy and Update**.
3. When the update is done, open the **Apps** tab of the site, click **Install App** and choose the app.

**Uninstall:** open the **Apps** tab of the site, click the three dots next to the app and choose **Uninstall**.

These steps follow [Frappe Cloud's own guide](https://docs.frappe.io/cloud/installing-an-app).

## How it works

```mermaid
flowchart TD
    A[Password login] --> C[Frappe checks the password]
    E[Email link, social login,<br/>LDAP, bench browse] --> D
    C --> D{on_login<br/>Administrator and block on?}
    D -->|Yes| Y[Refused, no session created]
    D -->|No| F[Session created]
```

| Hook | Handler | Purpose |
|------|---------|---------|
| `on_login` | `auth.validate_login` | Refuses every new session for `Administrator` |
| `before_request` | `auth.refuse_two_factor_prompt` | Refuses a login that Frappe has paused to ask for a verification code |
| `doc_events` → System Settings `validate` | `validations.validate_system_settings` | Needs another System Manager before the block can be turned on |
| `doc_events` → every doctype `before_validate`, `validate`, `on_update` and the events for submitted documents | `validations.check_disabling`, `validations.note_change`, `validations.require_system_manager` | Refuses a save that would leave no System Manager, then looks at the stored result and undoes the save if nobody is left. It runs for every doctype because any table of roles can take a role from a user |
| `doc_events` → User `before_rename` | `validations.check_merge` | Refuses to merge the last System Manager into another user |
| `has_permission` → User | `permissions.check_user_permission` | Refuses to delete the last System Manager before Frappe ends that user's sessions |
| `doc_events` → User and Has Role `on_trash`, `after_delete` | `validations.note_deletion`, `validations.require_system_manager` | The same, for a deletion |
| `after_install`, `after_migrate` | `install.after_install` | Creates the `block_administrator_login` Custom Field on System Settings, and turns off a block that nobody else could undo |
| `before_uninstall` | `install.before_uninstall` | Removes the Custom Field and its value |

The Custom Field is placed after `disable_user_pass_login`. If a later Frappe release drops that field, the app uses the next field in its list, or the end of the form.

## Tests

The integration tests run Frappe's own login and save code:

- `test_login.py`: password logins, other login methods and the Activity Log
- `test_lockout_guard.py`: the last System Manager, uninstall and migrate
- `test_block_administrator.py`: turning the block on and off

```bash
bench --site test-site.localhost set-config allow_tests true
bench --site test-site.localhost run-tests --app block_administrator
```

Run them on a test site, never on a live one.

## Version support

| Branch | Frappe | Status |
|--------|--------|--------|
| `version-16` | 16 | Current |
| `version-15` | 15 | Current |
| `develop` | 16 | Next release for Frappe 16 |

**Moving from version 0.0.1 of this app** (also released as 0.0.2 and 15.0.0)**:** [update](#update) as usual. If bench says that the app has local changes, delete the file that the old version left behind with `rm apps/block_administrator/yarn.lock` and try again. Your setting is carried over. Two things change:

- API keys of `Administrator` and sessions that were already open keep working while the block is on. Version 0.0.1 stopped those too.
- The block can no longer leave the site without a System Manager.

**Moving from Frappe 15 to 16:** don't uninstall the app. Switch it to the `version-16` branch along with Frappe, then run `bench --site your-site.com migrate`. Your setting is carried over.

## Credits

Built on the [Frappe Framework](https://frappeframework.com), the open-source, metadata-driven framework created by Frappe Technologies.

## License

Copyright (c) 2025 Immanuel Raj. Released under the [GNU General Public License v3.0](LICENSE) or any later version.
