import unittest
from unittest.mock import patch
from session import WebSession


class RequestMetrics(unittest.TestCase):
    def test_categories_do_not_expose_urls_and_repeat_counts_are_explicit(self):
        session = WebSession('https://school.example')
        row = {'url': 'https://school.example/learn/api/public/v1/courses/private/contents?fields=id',
               'status': 503, 'requests': 2, 'retries': 1, 'elapsed_ms': 125}
        session._record_requests([row, row])
        stats = session.metrics['classes']['revision_check']
        self.assertEqual(stats, dict(requests=4, retries=2, failures=2, elapsed_ms=250, repeated_urls=1))
        self.assertNotIn('private', str(session.metrics))
        self.assertNotIn('school.example', str(session.metrics))

    def test_identical_successful_requests_are_reused(self):
        session = WebSession('https://school.example')
        url = 'https://school.example/learn/api/v1/calendar'
        with patch.object(session, '_fetch_batch', return_value=[{'url': url, 'status': 200, 'text': '{}'}]) as fetch:
            session._fetch([url, url]); session._fetch([url])
        fetch.assert_called_once()
        self.assertEqual(session.metrics['cache_hits'], 2)
