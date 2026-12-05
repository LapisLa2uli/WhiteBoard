import threading
import time
import unittest
from unittest.mock import patch
import crawl
import server


class DownloadQueue(unittest.TestCase):
    def test_refresh_launch_reserves_session_before_starting_worker(self):
        def start(**kwargs):
            self.assertTrue(server._download_lock.locked())
            return {'busy': True}
        with patch.object(server, 'start_refresh', side_effect=start):
            self.assertTrue(server.handle('/api/refresh', {})['busy'])
        self.assertFalse(server._download_lock.locked())

    def test_waits_for_crawler_and_cancels_without_browser_navigation(self):
        done = threading.Event()
        cancel = threading.Event()
        with patch.object(crawl, 'progress', {'busy': True}), patch.object(crawl, '_done', done), patch.object(server, '_download_cancel', cancel), patch.object(server, '_download_progress') as progress:
            result = []
            thread = threading.Thread(target=lambda: result.append(server._wait_for_download_session()))
            thread.start()
            time.sleep(.03)
            self.assertEqual(result, [])
            cancel.set()
            thread.join(1)
            self.assertEqual(result, [False])
            self.assertEqual(progress.call_args_list[0].kwargs['phase'], 'Queued')

    def test_resumes_only_after_browser_released(self):
        done = threading.Event()
        state = {'busy': True}
        with patch.object(crawl, 'progress', state), patch.object(crawl, '_done', done), patch.object(server, '_download_cancel', threading.Event()), patch.object(server, '_download_progress'):
            result = []
            thread = threading.Thread(target=lambda: result.append(server._wait_for_download_session()))
            thread.start()
            state['busy'] = False
            time.sleep(.12)
            self.assertEqual(result, [])
            done.set()
            thread.join(1)
            self.assertEqual(result, [True])
