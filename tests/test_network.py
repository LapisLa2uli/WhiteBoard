import unittest
import json
import re
from unittest.mock import patch
from session import WebSession


class NetworkTests(unittest.TestCase):
    def test_metadata_backoff_preserves_all_urls_and_caps_parallelism(self):
        session = WebSession('https://school.example')
        session.concurrency = 32
        session._tell = lambda *args: None
        urls = [f'https://school.example/{i}' for i in range(60)]
        batches = []
        def run(script, key):
            batch = json.loads(re.search(r'urls = (\[.*?\]);', script).group(1))
            batches.append(batch)
            return [{'url': url, 'final_url': url, 'status': 200, 'headers': {'content-length': '128', 'content-type': 'application/pdf'},
                     'requests': 2 if len(batches) == 1 and index == 0 else 1,
                     'throttled': int(len(batches) == 1 and index == 0)} for index, url in enumerate(batch)]
        with patch.object(session, '_run_batch_script', side_effect=run):
            result = session.get_file_metadata_many(urls)
        self.assertEqual([len(batch) for batch in batches], [24, 16, 16, 4])
        self.assertEqual([url for batch in batches for url in batch], urls)
        self.assertTrue(all(size == 128 for size in result.values()))
        self.assertEqual(session.metrics['requests'], 61)
        self.assertEqual(session.metrics['throttled_attempts'], 1)

    def test_recovered_throttling_counts_retries_and_reduces_future_pressure(self):
        session = WebSession('https://school.example')
        session.concurrency = 24
        rows = [{'url': 'https://school.example/a', 'status': 200, 'text': '{}',
                 'requests': 3, 'throttled': 2}]
        with patch.object(session, '_fetch_batch', return_value=rows):
            session._fetch(['https://school.example/a'])
        self.assertEqual(session.metrics['requests'], 3)
        self.assertEqual(session.metrics['throttled_attempts'], 2)
        self.assertEqual(session.concurrency, 12)

    def test_workload_limits_respect_backoff_and_legacy_sessions(self):
        from blackboard.api import _request_batch_size
        session = WebSession('https://school.example')
        session.grade_batch_size = 24
        session.concurrency = 12
        self.assertEqual(_request_batch_size(session, 'grade_batch_size', 8), 12)
        self.assertEqual(_request_batch_size(object(), 'grade_batch_size', 8), 8)

    def test_throttling_reduces_batch_size_without_skipping_requests(self):
        session = WebSession('https://school.example')
        session.concurrency = 24
        urls = [f'https://school.example/{i}' for i in range(60)]
        batches = []
        def fetch(batch, accept):
            batches.append(list(batch))
            return [{'url': url, 'status': 429 if len(batches) == 1 else 200, 'text': '{}'} for url in batch]
        with patch.object(session, '_fetch_batch', side_effect=fetch):
            self.assertEqual(len(session._fetch(urls)), 60)
        self.assertEqual([len(batch) for batch in batches], [24, 12, 12, 12])
        self.assertEqual([url for batch in batches for url in batch], urls)

    def test_successful_duplicate_requests_share_one_fetch(self):
        session = WebSession('https://school.example')
        with patch.object(session,'_fetch_batch',return_value=[{'url':'https://school.example/a','status':200,'text':'{}'}]) as fetch:
            first=session._fetch(['https://school.example/a']*2)
            second=session._fetch(['https://school.example/a'])
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(first[0],second[0])

    def test_invalid_json_is_an_explicit_failure(self):
        session = WebSession('https://school.example')
        with patch.object(session,'_fetch',return_value=[{'url':'/a','status':200,'text':'{"truncated":'}]):
            row=session.get_json_many(['/a'])[0]
            self.assertEqual(row['status'],0)
            self.assertTrue(row['error'])
            self.assertTrue(session.request_warnings)
