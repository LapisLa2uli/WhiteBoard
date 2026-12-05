import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import data
from browser_credentials import remove_legacy_credentials
from secure_storage import save_secret


class BrowserCleanupTests(unittest.TestCase):
    def test_locked_storage_does_not_prevent_startup_and_keeps_retry_marker(self):
        from secure_storage import SecretStorageError
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'browser-login.secret'
            path.write_bytes(b'placeholder')
            with patch.object(data, 'APP_DIR', root), patch.object(data, 'DATA_DIR', root), \
                    patch('browser_credentials.delete_secret', side_effect=SecretStorageError('locked')) as delete, \
                    self.assertLogs('browser_credentials', level='WARNING'):
                remove_legacy_credentials()
            delete.assert_called_once_with(path)
            self.assertTrue(path.exists())

    def test_migration_removes_only_retired_credentials_across_profiles(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            secrets = [root / 'accounts' / key / 'browser-login.secret' for key in ('first', 'second')]
            for path in secrets:
                save_secret(path, {'password': 'synthetic-secret'})
            unrelated = secrets[0].with_name('settings.json')
            unrelated.write_text('{}')
            with patch.object(data, 'APP_DIR', root), patch.object(data, 'DATA_DIR', secrets[0].parent):
                remove_legacy_credentials()
                remove_legacy_credentials()
            self.assertTrue(unrelated.exists())
            self.assertTrue(all(not p.exists() for p in secrets))

    def test_successful_login_no_longer_saves_browser_password(self):
        import accounts
        import crawl
        from blackboard.auth import SessionError
        old_root, old_key = data.APP_DIR, data.DATA_DIR.name
        try:
            with tempfile.TemporaryDirectory() as folder:
                data.APP_DIR = Path(folder)
                accounts.activate('https://school.example', {'id': '1'}, 'student')
                session = Mock(user={'id': '1'})
                with patch.object(crawl, 'WebSession', return_value=session), \
                        patch.object(crawl, 'fetch_snapshot', side_effect=SessionError('Stop after login')), \
                        patch.object(crawl, '_title'), patch('host.return_to_app'):
                    crawl.start_login('student', 'test-password', 'https://school.example')
                    self.assertTrue(crawl._done.wait(5))
                self.assertFalse((data.DATA_DIR / 'browser-login.secret').exists())
                crawl.reset_progress()
        finally:
            data.APP_DIR = old_root
            data.use_profile(old_key)
