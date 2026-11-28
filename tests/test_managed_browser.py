import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch, call

import accounts
import browser_credentials as credentials
from browser_devtools import Connection, DevToolsError
import data
from managed_browser import Browser, LOGIN_FUNCTION
from blackboard.store import load_settings, save_settings


class CredentialTests(unittest.TestCase):
    def setUp(self):
        self.old_root, self.old_key = data.APP_DIR, data.DATA_DIR.name
        self.temp = tempfile.TemporaryDirectory()
        data.APP_DIR = Path(self.temp.name)
        accounts.activate('https://school.example', {'id': '1'}, 'student')

    def tearDown(self):
        data.APP_DIR = self.old_root
        data.use_profile(self.old_key)
        self.temp.cleanup()

    def save(self):
        credentials.remember('https://school.example', {'id': '1'}, 'student', 'private-test-password')

    def test_encrypted_roundtrip_and_account_isolation(self):
        self.save()
        path = data.DATA_DIR / 'browser-login.secret'
        self.assertNotIn(b'private-test-password', path.read_bytes())
        self.assertEqual(credentials.read(load_settings())['password'], 'private-test-password')
        prefs = load_settings()
        for key, value in [('base_url', 'https://different.example'), ('username', 'other'), ('browser_auto_signin', False)]:
            self.assertIsNone(credentials.read({**prefs, key: value}))
        accounts.activate('https://school.example', {'id': '2'}, 'student')
        self.assertIsNone(credentials.read(load_settings()))

    def test_wrong_profile_cannot_save_credentials(self):
        with self.assertRaises(ValueError):
            credentials.remember('https://other.example', {'id': '1'}, 'student', 'secret')
        self.assertFalse((data.DATA_DIR / 'browser-login.secret').exists())

    def test_offline_expired_and_unreadable_secrets_are_not_used(self):
        self.save()
        with patch('accounts.is_offline', return_value=True):
            self.assertIsNone(credentials.read(load_settings()))
        accounts.require_login()
        self.assertIsNone(credentials.read(load_settings()))
        accounts.activate('https://school.example', {'id': '1'}, 'student')
        (data.DATA_DIR / 'browser-login.secret').write_bytes(b'invalid')
        self.assertIsNone(credentials.read(load_settings()))

    def test_logout_removes_secret_even_with_offline_copy(self):
        self.save()
        path = data.DATA_DIR / 'browser-login.secret'
        with patch('host.clear_cookies'), patch('crawl.cancel_job'), patch('crawl.reset_progress'), patch('managed_browser.browser.close') as close:
            accounts.logout(keep_offline=True, keep_crawl_cache=False)
        self.assertFalse(path.exists())
        close.assert_called_once()

    def test_disabling_setting_deletes_secret_and_stops_browser(self):
        import server
        self.save()
        with patch('managed_browser.browser.close') as close:
            result = server.Handler._save_settings(object.__new__(server.Handler), {'browser_auto_signin': False})
        self.assertFalse(result['patch']['browser_auto_signin'])
        self.assertFalse((data.DATA_DIR / 'browser-login.secret').exists())
        close.assert_called_once()

    def test_open_uses_managed_browser_only_for_verified_school_credentials(self):
        import server
        self.save()
        prefs = load_settings()
        prefs['page_opener'] = 'edge'
        save_settings(prefs)
        with patch.object(server, '_launch_target', return_value=('https://school.example/work', 'Work')), \
                patch('managed_browser.browser.open', return_value={'ok': True, 'managed': True}) as opened, \
                patch.object(server, '_start_browser') as regular:
            result = server._open_page({})
            self.assertTrue(result['managed'])
            self.assertEqual(opened.call_args.args[3]['username'], 'student')
            self.assertTrue(opened.call_args.args[4]())
            from managed_browser import browser
            with patch.object(browser, 'generation', browser.generation + 1):
                self.assertFalse(opened.call_args.args[4]())
            accounts.require_login()
            self.assertFalse(opened.call_args.args[4]())
            regular.assert_not_called()

    def test_missing_managed_browser_falls_back_to_original_page(self):
        import server
        self.save()
        prefs = load_settings()
        prefs['page_opener'] = 'edge'
        save_settings(prefs)
        with patch.object(server, '_launch_target', return_value=('https://school.example/file.pdf', 'File')), \
                patch('managed_browser.browser.open', return_value={'ok': False, 'unavailable': True}), \
                patch('host.open_document') as builtin:
            self.assertTrue(server._open_page({})['fallback'])
            builtin.assert_called_once_with('https://school.example/file.pdf', 'File')

    def test_only_verified_password_logins_are_saved(self):
        import crawl
        from blackboard.auth import SessionError
        for interactive, authenticated, fail in [(False, True, False), (False, False, False), (True, True, False), (False, True, True)]:
            with self.subTest(interactive=interactive, authenticated=authenticated, fail=fail):
                session = Mock(user={'id': '1'}, password_authenticated=authenticated)
                if fail:
                    session.login.side_effect = SessionError('Invalid test credentials')
                with patch.object(crawl, 'WebSession', return_value=session), \
                        patch.object(crawl, 'fetch_snapshot', side_effect=SessionError('Stop test after authentication')), \
                        patch.object(crawl, '_title'), patch('host.return_to_app'):
                    crawl.start_login('student', 'test-password', 'https://school.example', interactive=interactive)
                    self.assertTrue(crawl._done.wait(5))
                self.assertEqual((data.DATA_DIR / 'browser-login.secret').exists(), not interactive and authenticated and not fail)
                crawl.reset_progress()


class ManagedBrowserTests(unittest.TestCase):
    def configured(self):
        browser = Browser()
        browser.connection = Mock()
        browser.connection.call.side_effect = lambda method, *args, **kwargs: {
            'Target.createTarget': {'targetId': 'tab'},
            'Target.attachToTarget': {'sessionId': 'session'},
        }.get(method, {})
        browser._start = Mock(return_value='edge')
        browser._account_matches = Mock(return_value='match')
        return browser

    def open(self, browser, active=lambda: True):
        return browser.open('edge', 'account', 'https://school.example/webapps/login/?new_loc=%2Fwork',
            {'origin': 'https://school.example', 'account': '1', 'username': 'student', 'password': 'test-only'}, active)

    def test_one_submission_then_verified_destination(self):
        browser = self.configured()
        browser._login_step = Mock(side_effect=['form', 'submitted', 'page'])
        with patch.object(browser.cancel, 'wait'):
            self.assertTrue(self.open(browser)['managed'])
        submissions = [c for c in browser._login_step.call_args_list if len(c.args) == 4]
        self.assertEqual(len(submissions), 1)
        browser._account_matches.assert_called_once()

    def test_existing_browser_session_never_receives_password(self):
        browser = self.configured()
        browser._login_step = Mock(return_value='page')
        self.assertTrue(self.open(browser)['ok'])
        self.assertEqual(len(browser._login_step.call_args.args), 2)

    def test_different_browser_account_is_rejected(self):
        browser = self.configured()
        browser._login_step = Mock(return_value='page')
        browser._account_matches.return_value = 'different'
        self.assertFalse(self.open(browser)['ok'])
        self.assertIn(call('Target.closeTarget', {'targetId': 'tab'}), browser.connection.call.call_args_list)

    def test_external_sso_is_left_for_manual_completion(self):
        browser = self.configured()
        browser._login_step = Mock(return_value='manual')
        self.assertIn('Complete sign-in', self.open(browser)['message'])
        self.assertEqual(len(browser._login_step.call_args.args), 2)

    def test_rejected_password_is_not_resubmitted_and_cancel_stops(self):
        browser = self.configured()
        browser._login_step = Mock(side_effect=['form', 'submitted', 'form'])
        waits = [False, True]
        def wait(_):
            if waits.pop(0):
                browser.cancel.set()
        with patch.object(browser.cancel, 'wait', side_effect=wait):
            self.assertFalse(self.open(browser)['ok'])
        self.assertEqual(sum(len(c.args) == 4 for c in browser._login_step.call_args_list), 1)

    def test_account_change_before_fill_prevents_credential_entry(self):
        browser = self.configured()
        browser._login_step = Mock(return_value='form')
        active = Mock(side_effect=[True, True, True, False, False])
        self.assertFalse(self.open(browser, active)['ok'])
        self.assertEqual(len(browser._login_step.call_args.args), 2)

    def test_remote_devtools_connections_are_rejected(self):
        for url in ('ws://school.example:9222/devtools/browser/a', 'ws://localhost:9222/devtools/browser/a', 'wss://127.0.0.1:9222/devtools/browser/a'):
            with self.assertRaises(DevToolsError):
                Connection(url)

    def test_managed_launch_uses_own_profile_and_closes_it(self):
        browser = Browser()
        def start(args, **kwargs):
            self.assertIn('--remote-debugging-address=127.0.0.1', args)
            self.assertNotIn('--remote-allow-origins=*', args)
            self.assertNotIn('--ignore-certificate-errors', args)
            folder = Path(next(a.split('=', 1)[1] for a in args if a.startswith('--user-data-dir=')))
            (folder / 'DevToolsActivePort').write_text('12345\n/devtools/browser/test\n')
            return Mock(poll=Mock(return_value=None))
        with patch('managed_browser.executable', return_value=Path('test-browser')), \
                patch('managed_browser.subprocess.Popen', side_effect=start), \
                patch('managed_browser.Connection'):
            browser._start('edge', 'account')
            folder = browser.profile
            self.assertFalse(json.loads((folder / 'Default/Preferences').read_text())['credentials_enable_service'])
            browser.close()
        self.assertFalse(folder.exists())

    def test_macos_browser_paths(self):
        from managed_browser import executable
        with patch('managed_browser.sys.platform', 'darwin'), patch.object(Path, 'is_file', return_value=True):
            self.assertEqual(executable('chrome').as_posix(), '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
            self.assertEqual(executable('edge').as_posix(), '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge')

    def test_form_origin_and_submission_guards(self):
        script = Path('tests/browser_autofill.cjs').read_text().replace('__LOGIN_FUNCTION__', json.dumps(LOGIN_FUNCTION))
        result = subprocess.run(['node'], input=script, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
