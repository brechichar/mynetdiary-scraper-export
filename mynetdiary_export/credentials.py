"""Credential management: macOS Keychain (primary) with env var fallback."""

import os

import keyring

KEYRING_SERVICE = "mynetdiary"
_USERNAME_KEY = "username"
_PASSWORD_KEY = "password"

# Env var fallback — set these or store in a .env file sourced before running
_ENV_USERNAME = "MYNETDIARY_USERNAME"
_ENV_PASSWORD = "MYNETDIARY_PASSWORD"


class CredentialsNotFoundError(Exception):
    """Raised when credentials are not found in the keychain."""


def _load_dotenv() -> None:
    """Load a .env file from known locations if python-dotenv is available."""
    try:
        from dotenv import load_dotenv  # type: ignore
    except ImportError:
        return

    candidates = [
        os.path.expanduser("~/.mynetdiary.env"),
        "/mnt/healthtracker/.env",
        os.path.join(os.path.dirname(__file__), "..", ".env"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            load_dotenv(path)
            return


def get_credentials() -> tuple[str, str]:
    """Retrieve username and password.

    Tries (in order):
    1. macOS Keychain via keyring
    2. Environment variables MYNETDIARY_USERNAME / MYNETDIARY_PASSWORD
       (also checks .env files at ~/.mynetdiary.env and /mnt/healthtracker/.env)

    Returns:
        (username, password) tuple.

    Raises:
        CredentialsNotFoundError: If credentials are not found anywhere.
    """
    # 1. Try keyring
    try:
        username = keyring.get_password(KEYRING_SERVICE, _USERNAME_KEY)
        password = keyring.get_password(KEYRING_SERVICE, _PASSWORD_KEY)
        if username and password:
            return username, password
    except Exception:
        pass

    # 2. Fall back to environment variables (load .env first)
    _load_dotenv()
    username = os.environ.get(_ENV_USERNAME)
    password = os.environ.get(_ENV_PASSWORD)

    if username and password:
        return username, password

    raise CredentialsNotFoundError(
        "MyNetDiary credentials not found. Either:\n"
        "  - macOS: run `uv run python scripts/setup_credentials.py`\n"
        f"  - Any platform: set {_ENV_USERNAME} and {_ENV_PASSWORD} env vars,\n"
        "    or create /mnt/healthtracker/.env with those values"
    )


def store_credentials(username: str, password: str) -> None:
    """Store username and password in the keychain.

    Args:
        username: MyNetDiary account email/username.
        password: MyNetDiary account password.
    """
    keyring.set_password(KEYRING_SERVICE, _USERNAME_KEY, username)
    keyring.set_password(KEYRING_SERVICE, _PASSWORD_KEY, password)


def delete_credentials() -> None:
    """Remove MyNetDiary credentials from the keychain."""
    try:
        keyring.delete_password(KEYRING_SERVICE, _USERNAME_KEY)
    except keyring.errors.PasswordDeleteError:
        pass
    try:
        keyring.delete_password(KEYRING_SERVICE, _PASSWORD_KEY)
    except keyring.errors.PasswordDeleteError:
        pass
