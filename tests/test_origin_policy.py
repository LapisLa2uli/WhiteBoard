import unittest
from blackboard.auth import same_site, resolve_url


class OriginPolicyTests(unittest.TestCase):
    def test_authenticated_requests_require_exact_https_origin(self):
        base='https://school.example'
        self.assertTrue(same_site(base, base+':443/a'))
        for target in ('http://school.example/a','https://child.school.example/a','https://school.example:8443/a',
                       'https://u:p@school.example/a','https://other.example/a','https://school.example/a\\b',
                       'https://school.example/a\n'):
            self.assertFalse(same_site(base,target),target)
        self.assertFalse(same_site(base,resolve_url(base,'//other.example/a')))
