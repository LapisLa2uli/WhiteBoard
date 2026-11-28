"""Verified, account-bound credentials for the optional managed browser."""
import data
from accounts import school_origin, profile_key
from secure_storage import load_secret, save_secret, delete_secret, SecretStorageError


def forget():
    delete_secret(data.DATA_DIR / 'browser-login.secret')


def remember(origin, user, username, password):
    """Call only after password authentication and account activation succeed."""
    origin = school_origin(origin)
    account = str(user.get('id') or user.get('uuid') or '')
    if data.DATA_DIR.name != profile_key(origin, account):
        raise ValueError('The browser credentials do not match the active account.')
    if not username or not password:
        return
    save_secret(data.DATA_DIR / 'browser-login.secret', {
        'origin': origin, 'account': account, 'username': username, 'password': password,
    })


def read(settings):
    from accounts import is_offline, auth_required
    if not settings.get('browser_auto_signin', True) or is_offline() or auth_required():
        return None
    try:
        record = load_secret(data.DATA_DIR / 'browser-login.secret')
        if not isinstance(record, dict):
            return None
        origin = school_origin(settings.get('base_url', ''))
        if (record.get('origin') != origin
                or record.get('username') != settings.get('username')
                or data.DATA_DIR.name != profile_key(origin, record.get('account', ''))
                or not isinstance(record.get('password'), str) or not record['password']):
            return None
        return record
    except (OSError, ValueError, SecretStorageError):
        return None
