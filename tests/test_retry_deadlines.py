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
