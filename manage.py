"""Owner account setup.  Usage:  python manage.py set-owner

Creates or replaces the single owner login (the website's /owner/setup page can also do this the first time). The password is never stored, only a salted hash.
For automated setups the NIRMITHA_OWNER_USER and NIRMITHA_OWNER_PASSWORD variables can be used.
"""
import getpass
import os
import sys

from werkzeug.security import generate_password_hash

import envfile  # noqa: F401  (must come first: loads .env)
import db
import site_data
import store  # noqa: F401  (imports kept so the schema is created the same way as the app)

MIN_LEN = 12


def password_problem(pw, username):
    if len(pw) < MIN_LEN:
        return f"The password must be at least {MIN_LEN} characters."
    if len(set(pw)) < 5:
        return "The password is too repetitive."
    if pw.lower() == username.lower():
        return "The password must not be the same as the username."
    return None


def set_owner(username, password, email=None):
    db.init_db(site_data.SEED_PROJECTS, site_data.PLACEHOLDER_LOCATION, site_data.SERVICE_SEED)
    with db.connect() as con:
        con.execute(
            "INSERT INTO owner(id,username,password_hash,email) VALUES(1,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET username=excluded.username, password_hash=excluded.password_hash, "
            "email=COALESCE(excluded.email, owner.email), updated_at=datetime('now')",
            (username, generate_password_hash(password), email),
        )


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "set-owner":
        print(__doc__)
        return 1
    username = os.getenv("NIRMITHA_OWNER_USER") or input("Owner username [owner]: ").strip() or "owner"
    email = (os.getenv("NIRMITHA_OWNER_EMAIL") or input("Recovery email for password reset codes (optional): ").strip()) or None
    password = os.getenv("NIRMITHA_OWNER_PASSWORD")
    if password is None:
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Repeat password: "):
            print("The passwords do not match.")
            return 1
    problem = password_problem(password, username)
    if problem:
        print(problem)
        return 1
    set_owner(username, password, email)
    print(f"Owner account '{username}' saved. You can now sign in at /owner/login.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
