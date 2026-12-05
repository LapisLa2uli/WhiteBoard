import threading
import unittest
from unittest.mock import patch
import session


class RetryDeadlineTests(unittest.TestCase):
    def tearDown(self):
        session._origin_retry_until.clear()

    def test_long_retry_is_origin_wide_and_only_retries_failed_urls(self):
        web = session.WebSession('https://school.example')
        rows = [[{'url':'a','status':200}, {'url':'b','status':429,'retry_after':120,'throttled':1}], [{'url':'b','status':200}]]
        with patch.object(web,'_execute_batch_script',side_effect=rows) as execute, patch.object(web,'_wait_for_origin') as wait, patch.object(session.time,'time',return_value=1000):
            result = web._run_batch_script('const urls = ["a", "b"];', 'k')
        self.assertEqual(session._origin_retry_until[web.base_url],1120)
        self.assertEqual(execute.call_args.args[0], 'const urls = ["b"];')
        self.assertEqual(wait.call_count,2)
        self.assertEqual(result[1]['requests'],2)

    def test_cancel_during_long_wait_is_immediate(self):
        web=session.WebSession('https://school.example')
        web.cancel_event=threading.Event();web.cancel_event.set()
        session._origin_retry_until[web.base_url]=session.time.time()+120
        with self.assertRaises(session.SessionError):web._wait_for_origin()

    def test_actual_wait_does_not_send_before_server_deadline(self):
        web = session.WebSession('https://school.example')
        clock = [1000.0]; sent = []
        def execute(*args):
            sent.append(clock[0])
            return [{'url': 'a', 'status': 429, 'retry_after': 120}] if len(sent) == 1 else [{'url':'a', 'status':200}]
        with patch.object(web, '_execute_batch_script', side_effect=execute), patch.object(web, '_tell'), patch.object(session.time, 'time', side_effect=lambda:clock[0]), patch.object(session.time, 'sleep', side_effect=lambda seconds:clock.__setitem__(0, clock[0] + seconds)):
            web._run_batch_script('const urls = ["a"];', 'k')
        self.assertGreaterEqual(sent[1], 1120)
