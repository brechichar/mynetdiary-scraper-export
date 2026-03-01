#!/usr/bin/env python3
"""One-time interactive credential storage for MyNetDiary.

Usage:
    uv run python scripts/setup_credentials.py             # store credentials
    uv run python scripts/setup_credentials.py --update    # rotate password
    uv run python scripts/setup_credentials.py --delete    # remove from keychain
"""

import argparse
import getpass
import sys

# Allow running from project root without installing the package
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mynetdiary_export.credentials import (
    CredentialsNotFoundError,
    delete_credentials,
    get_credentials,
    store_credentials,
)


def cmd_store(update: bool = False) -> None:
    """Prompt for and store credentials."""
    if not update:
        # Check if credentials already exist
        try:
            existing_user, _ = get_credentials()
            print(f"Credentials already stored for user: {existing_user}")
            print("Use --update to replace them.")
            sys.exit(0)
        except CredentialsNotFoundError:
            pass

    print("Enter your MyNetDiary credentials.")
    username = input("Email / username: ").strip()
    if not username:
        print("Error: username cannot be empty.", file=sys.stderr)
        sys.exit(1)

    password = getpass.getpass("Password: ")
    if not password:
        print("Error: password cannot be empty.", file=sys.stderr)
        sys.exit(1)

    store_credentials(username, password)
    print(f"Credentials stored in macOS Keychain under service 'mynetdiary'.")
    print(f"You can verify in Keychain Access.app by searching for 'mynetdiary'.")


def cmd_delete() -> None:
    """Remove credentials from keychain."""
    try:
        username, _ = get_credentials()
        delete_credentials()
        print(f"Credentials for '{username}' removed from keychain.")
    except CredentialsNotFoundError:
        print("No credentials found in keychain — nothing to delete.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Manage MyNetDiary credentials in macOS Keychain."
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--update",
        action="store_true",
        help="Replace existing credentials with new ones.",
    )
    group.add_argument(
        "--delete",
        action="store_true",
        help="Remove credentials from keychain.",
    )
    args = parser.parse_args()

    if args.delete:
        cmd_delete()
    else:
        cmd_store(update=args.update)


if __name__ == "__main__":
    main()
