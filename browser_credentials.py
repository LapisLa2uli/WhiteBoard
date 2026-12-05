"""Remove credentials left by the retired managed-browser feature."""
import data
import logging
from secure_storage import delete_secret, SecretStorageError


def forget():
    delete_secret(data.DATA_DIR / 'browser-login.secret')


def remove_legacy_credentials():
    # Only known credential files in this application's account directories.
    paths = set((data.APP_DIR / 'accounts').glob('*/browser-login.secret'))
    paths.add(data.DATA_DIR / 'browser-login.secret')
    for path in paths:
        if path.exists():
            try:
                delete_secret(path)
            except (OSError, SecretStorageError):
                # A locked Keychain must not prevent the app from opening.
                # Retain the marker so the next launch retries the deletion.
                logging.getLogger(__name__).warning('Could not remove retired browser credentials; will retry at next startup.')
