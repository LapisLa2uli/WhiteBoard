import threading
import urllib.request
import urllib.error
import urllib.parse
import unittest
from unittest.mock import patch
import app.google_calendar as google

class OAuthCallbacks(unittest.TestCase):
    def test_unrelated_requests_do_not_end_login_or_claim_success(self):
        responses=[]; visitors=[]
        def browser(url):
            q=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            callback=q['redirect_uri'][0]; state=q['state'][0]
            def visit():
                for tail in ['favicon.ico', '?state=wrong&code=bad', '?state='+state+'&code=valid']:
                    try:
                        with urllib.request.urlopen(callback+tail, timeout=3) as r: responses.append((r.status,r.read().decode()))
                    except urllib.error.HTTPError as e: responses.append((e.code,e.read().decode()))
            thread=threading.Thread(target=visit);visitors.append(thread);thread.start()
        with patch.object(google.webbrowser,'open',side_effect=browser), patch.object(google,'_token_request',return_value={'refresh_token':'r','access_token':'a'}) as token, patch.object(google,'load_account',return_value={}), patch.object(google,'save_account'), patch.object(google,'_email',return_value='demo'):
            google.sign_in('client','secret',timeout=5)
        for thread in visitors: thread.join(3)
        self.assertEqual([r[0] for r in responses],[400,400,200])
        self.assertNotIn('sign-in complete',responses[0][1])
        self.assertEqual(token.call_args.args[0]['code'],'valid')

    def test_cancel_does_not_exchange_tokens(self):
        with patch.object(google.webbrowser,'open'), patch.object(google,'_token_request') as token:
            with self.assertRaisesRegex(google.GoogleCalendarError,'cancelled'):
                google.sign_in('client','secret',cancelled=lambda:True)
            token.assert_not_called()
