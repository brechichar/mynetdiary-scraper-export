"""macOS Keychain credential management via keyring."""

import keyring

KEYRING_SERVICE = "mynetdiary"
_USERNAME_KEY = "username"
_PASSWORD_KEY = "password"


class CredentialsNotFoundError(Exception):
    """Raised when credentials are not found in the keychain."""


def get_credentials() -> tuple[str, str]:
    """Retrieve username and password from the keychain.

    Returns:
        (username, password) tuple.

    Raises:
        CredentialsNotFoundError: If credentials have not been stored yet.
    """
    username = keyring.get_password(KEYRING_SERVICE, _USERNAME_KEY)
    password = keyring.get_password(KEYRING_SERVICE, _PASSWORD_KEY)

    if not username or not password:
        raise CredentialsNotFoundError(
            "MyNetDiary credentials not found in keychain. "
            "Run: uv run python scripts/setup_credentials.py"
        )

    return username, password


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
