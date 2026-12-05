import unittest
from urllib.parse import urlparse, parse_qs
from unittest.mock import patch, Mock
import server


class BrowserOpenTests(unittest.TestCase):
    def test_old_preferences_migrate_and_default_is_automatic(self):
        import json
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from blackboard import store
        with TemporaryDirectory() as folder, patch.object(store, 'SETTINGS_PATH', Path(folder) / 'settings.json'):
            self.assertEqual(store.load_settings()['page_opener'], 'auto')
            for choice in ('chrome', 'edge', 'chrome_regular', 'edge_regular', 'system', '', 'unknown'):
                store.SETTINGS_PATH.write_text(json.dumps({'page_opener': choice, 'browser_auto_signin': True}))
                prefs = store.load_settings()
                self.assertEqual(prefs['page_opener'], 'auto')
                self.assertNotIn('browser_auto_signin', prefs)
                store.save_settings(prefs)
                self.assertEqual(store.load_settings()['page_opener'], 'auto')
            store.save_settings({'page_opener': 'builtin'})
            self.assertEqual(store.load_settings()['page_opener'], 'builtin')

    def test_priority_order_and_fallback_on_both_platforms(self):
        import subprocess
        target, wrapped = 'https://school.example/file', 'https://school.example/webapps/login/?new_loc=%2Ffile'
        for platform, second in [('win32', 'edge'), ('darwin', 'safari')]:
            for outcomes, expected in [([True], 'chrome'), ([False, True], second),
                                        ([False, False], 'builtin'),
                                        ([OSError('missing'), True], second),
                                        ([RuntimeError('failed'), False], 'builtin')]:
                with self.subTest(platform=platform, outcomes=outcomes), patch.object(server.sys, 'platform', platform):
                    start, builtin = Mock(side_effect=outcomes), Mock()
                    result = server._dispatch_open('auto', target, 'File', start=start, builtin=builtin, external_target=wrapped)
                    self.assertEqual(result['opened_with'], expected)
                    self.assertEqual([c.args for c in start.call_args_list], [(name, wrapped) for name in ['chrome', second][:len(outcomes)]])
                    if expected == 'builtin':
                        builtin.assert_called_once_with(target, 'File')
                    else:
                        builtin.assert_not_called()

    def test_explicit_builtin_does_not_try_external_browsers(self):
        start, builtin = Mock(), Mock()
        result = server._dispatch_open('builtin', 'https://school.example/file', 'File', start=start, builtin=builtin)
        start.assert_not_called()
        self.assertEqual(result['opened_with'], 'builtin')

    def test_mac_safari_and_failed_launch(self):
        import subprocess
        with patch.object(server.sys, 'platform', 'darwin'), patch('subprocess.run', return_value=Mock(returncode=0)) as launch:
            self.assertTrue(server._start_browser('safari', 'https://school.example'))
            self.assertEqual(launch.call_args.args[0], ['/usr/bin/open', '-a', 'Safari', 'https://school.example'])
            launch.side_effect = subprocess.TimeoutExpired('open', 10)
            self.assertFalse(server._start_browser('chrome', 'https://school.example'))

    def test_indexed_pdf_and_assignment_links_keep_their_exact_destinations(self):
        from blackboard.models import ContentNode, Snapshot
        for kind, url in [('file', 'https://school.example/bbcswebdav/pid-123-dt-content-rid-456_1/xid-456_1'),
                          ('file', 'https://school.example/learn/api/public/v1/courses/_1_1/contents/_2_1/attachments/_3_1/download'),
                          ('assignment', 'https://school.example/webapps/assignment/uploadAssignment?course_id=_1_1&content_id=_2_1')]:
            node = ContentNode('n', 'c', title='National Holiday Practice Exercises.pdf', kind=kind, open_url=url)
            with patch.object(server, 'load_settings', return_value={'base_url':'https://school.example'}), \
                    patch('present.load_snapshot', return_value=Snapshot(content_nodes=[node])):
                for body in ({'url':url}, {'id':'n'}):
                    self.assertEqual(server._launch_target(body)[0], url)

    def open_page(self, settings, target, body=None, opened=True):
        with patch.object(server, 'load_settings', return_value=settings), \
                patch.object(server, '_launch_target', return_value=(target, 'Essay')), \
                patch.object(server, '_start_browser', return_value=opened) as start, \
                patch('host.open_document') as builtin:
            result = server._open_page(body or {})
            return result, start.call_args_list, builtin.call_args_list

    def test_external_links_open_through_school_login_without_notice(self):
        targets = [
            'https://school.example/webapps/assignment/uploadAssignment?course_id=_1_1&content_id=_2_1',
            'https://school.example/bbcswebdav/xid-456_1',
            'https://school.example/file%20name.pdf?name=a%26b&v=1#page=2',
        ]
        for browser in ('system', 'edge', 'chrome'):
            for target in targets:
                settings = dict(base_url='https://school.example', page_opener=browser,
                                browser_notice_until={browser:99999999999})
                result, calls, builtin = self.open_page(settings, target)
                self.assertNotIn('browser_notice', result)
                self.assertEqual(result['url'], target)
                self.assertEqual(calls[0].args[0], 'chrome')
                url = urlparse(calls[0].args[1])
                self.assertEqual(url.path, '/webapps/login/')
                self.assertEqual(parse_qs(url.query)['new_loc'], [target.removeprefix('https://school.example')])
                self.assertEqual(builtin, [])

    def test_fallback_uses_original_destination_not_login_wrapper(self):
        target = 'https://school.example/bbcswebdav/xid-123_1'
        result, calls, builtin = self.open_page(dict(base_url='https://school.example',page_opener='edge'), target, opened=False)
        self.assertTrue(result['fallback'])
        self.assertEqual(builtin[0].args, (target, 'Essay'))

    def test_return_destination_is_same_origin_and_not_nested(self):
        for target in (
            'https://other.example/file', 'http://school.example/file',
            'https://school.example:444/file', 'https://school.example.attacker.test/file',
            'https://user:pass@school.example/file', 'javascript:alert(1)',
            'https://school.example//other.example/file',
            'https://school.example/%252fother.example/file',
            'https://school.example/%5cother.example/file',
            'https://school.example/%0d%0aLocation:other',
            'https://school.example/webapps/login/?new_loc=%2Fwork',
        ):
            self.assertEqual(server._blackboard_login_url('https://school.example', target), target)
        result = server._blackboard_login_url('https://SCHOOL.example:443/', 'https://school.example/work')
        self.assertEqual(parse_qs(urlparse(result).query), {'new_loc':['/work']})

    def test_builtin_and_other_sites_do_not_show_school_signin(self):
        settings = dict(base_url='https://school.example', page_opener='builtin')
        result, calls, builtin = self.open_page(settings, 'https://school.example/work')
        self.assertEqual(result['opened_with'], 'builtin')
        self.assertEqual(len(builtin), 1)
        settings['page_opener'] = 'system'
        for url in ('https://other.example/work', 'https://school.example.attacker.test/work'):
            result, calls, _ = self.open_page(settings, url)
            self.assertNotIn('browser_notice', result)
            self.assertEqual(calls[0].args, ('chrome', url))

    def test_missing_external_browser_falls_back(self):
        start, builtin = Mock(side_effect=OSError('missing')), Mock()
        result=server._dispatch_open('chrome','https://school.example/work','Work',start=start,builtin=builtin)
        self.assertTrue(result['fallback'])
        builtin.assert_called_once()

    def test_mac_uses_open_without_winreg(self):
        with patch.object(server.sys,'platform','darwin'), patch('subprocess.run',return_value=Mock(returncode=0)) as run:
            self.assertTrue(server._start_browser('chrome','https://school.example'))
            self.assertEqual(run.call_args.args[0][:3], ['/usr/bin/open','-a','Google Chrome'])
