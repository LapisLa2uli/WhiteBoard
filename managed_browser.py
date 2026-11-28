"""Automatic sign-in in a separate, temporary Chrome/Edge profile.

Only this process's browser is controlled. WhiteBoard does not put credentials
in URLs, process arguments, profile files, or its page bridge responses.
"""
import atexit
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from browser_devtools import Connection, DevToolsError


# Executed in an isolated world on the top-level document. Every call checks
# the live origin and form action again, including after dispatching input events.
LOGIN_FUNCTION = r'''function(origin, username, password) {
  if (location.href === 'about:blank') return 'waiting';
  if (location.origin !== origin || window !== window.top) return 'manual';
  if (!/^\/webapps\/login\/?$/i.test(location.pathname)) return 'page';
  if (document.readyState === 'loading') return 'waiting';
  const user = document.querySelector('input#user_id, input[name="user_id"], input[name="username"]');
  const pass = document.querySelector('input#password, input[name="password"]');
  if (!user || !pass || pass.type !== 'password') return 'manual';
  const form = pass.form;
  const button = document.querySelector('#entry-login, input[name="login"][type="submit"], button[type="submit"]');
  function safe() {
    if (!form || user.form !== form || form.method.toLowerCase() !== 'post') return false;
    const destination = new URL(form.action || location.href, location.href);
    if (destination.origin !== origin || destination.username || destination.password) return false;
    if (button && (button.form !== form ||
        (button.hasAttribute('formaction') && new URL(button.formAction).origin !== origin) ||
        (button.hasAttribute('formmethod') && button.formMethod.toLowerCase() !== 'post'))) return false;
    return !form.target || form.target === '_self';
  }
  if (!safe()) return 'manual';
  if (!password) return 'form';
  if ((user.value && user.value !== username) || pass.value) return 'manual';
  user.value = username;
  pass.value = password;
  for (const field of [user, pass]) {
    field.dispatchEvent(new Event('input', {bubbles:true}));
    field.dispatchEvent(new Event('change', {bubbles:true}));
  }
  if (location.origin !== origin || !safe()) {
    pass.value = ''; user.value = ''; return 'manual';
  }
  if (button) button.click();
  else form.requestSubmit();
  return 'submitted';
}'''


def executable(kind):
    if sys.platform == 'win32':
        from server import _browser_executable
        return _browser_executable(kind)
    if sys.platform == 'darwin':
        name = {'chrome': 'Google Chrome', 'edge': 'Microsoft Edge'}.get(kind)
        if name:
            for root in (Path('/Applications'), Path.home() / 'Applications'):
                path = root / (name + '.app') / 'Contents' / 'MacOS' / name
                if path.is_file():
                    return path
    return None


class Browser:
    def __init__(self):
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.process = None
        self.connection = None
        self.profile = None
        self.owner = None
        self.generation = 0
        self.closing = False

    def close(self):
        self.closing = True
        self.generation += 1
        self.cancel.set()
        try:
            with self.lock:
                self._dispose()
        finally:
            self.closing = False

    def _dispose(self):
        if self.connection:
            try:
                self.connection.call('Browser.close')
            except (OSError, ValueError, DevToolsError):
                pass
            self.connection.close()
            self.connection = None
        if self.process:
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
            self.process = None
        if self.profile:
            # Only the exact directory allocated by mkdtemp is removed.
            resolved = self.profile.resolve()
            if (resolved.parent == Path(tempfile.gettempdir()).resolve()
                    and resolved.name.startswith('whiteboard-browser-') and not self.profile.is_symlink()):
                shutil.rmtree(resolved, ignore_errors=True)
            self.profile = None
        self.owner = None

    def _start(self, kind, owner):
        choices = (['edge', 'chrome'] if sys.platform == 'win32' else ['chrome', 'edge']) if kind == 'system' else [kind]
        selected = None
        for name in choices:
            program = executable(name)
            if program:
                selected = name, program
                break
        if not selected:
            raise DevToolsError('Install Chrome or Edge to use automatic browser sign-in.')
        name, program = selected
        key = (str(owner), name)
        if self.connection and self.process.poll() is None and self.owner == key:
            return name
        self._dispose()
        self.profile = Path(tempfile.mkdtemp(prefix='whiteboard-browser-'))
        default = self.profile / 'Default'
        default.mkdir()
        (default / 'Preferences').write_text(json.dumps({
            'credentials_enable_service': False, 'profile': {'password_manager_enabled': False},
        }), encoding='utf-8')
        args = [str(program), '--user-data-dir=' + str(self.profile),
                '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=0',
                '--no-first-run', '--no-default-browser-check',
                '--disable-sync', '--disable-extensions',
                '--disable-background-mode', '--new-window', 'about:blank']
        self.process = subprocess.Popen(args, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
            creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0) if sys.platform == 'win32' else 0)
        deadline = time.monotonic() + 15
        endpoint = self.profile / 'DevToolsActivePort'
        while time.monotonic() < deadline and not self.cancel.is_set():
            if self.process.poll() is not None:
                break
            try:
                port, path, *_ = endpoint.read_text().splitlines()
                self.connection = Connection(f'ws://127.0.0.1:{int(port)}{path}')
                self.owner = key
                return name
            except (OSError, ValueError, DevToolsError):
                time.sleep(.1)
        raise DevToolsError('The separate browser could not start. Try again or use Built-in display.')

    def _login_step(self, session, origin, username='', password=''):
        tree = self.connection.call('Page.getFrameTree', session=session)
        frame = tree['frameTree']['frame']['id']
        world = self.connection.call('Page.createIsolatedWorld',
            {'frameId': frame, 'worldName': 'WhiteBoard sign-in'}, session)
        result = self.connection.call('Runtime.callFunctionOn', {
            'functionDeclaration': LOGIN_FUNCTION,
            'executionContextId': world['executionContextId'],
            'arguments': [{'value': value} for value in (origin, username, password)],
            'returnByValue': True,
        }, session)
        return result.get('result', {}).get('value', 'waiting')

    def _account_matches(self, session, credentials):
        expression = '''(async () => {
          if (location.origin !== ORIGIN) return 'unknown';
          const controller = new AbortController();
          const timer = setTimeout(() => controller.abort(), 3000);
          try {
            const response = await fetch('/learn/api/v1/users/me', {
              credentials:'same-origin', mode:'same-origin', redirect:'error',
              signal:controller.signal, cache:'no-store'});
            if (!response.ok) return 'unknown';
            const user = await response.json();
            const id = user.id || user.uuid;
            return !id ? 'unknown' : String(id) === ACCOUNT ? 'match' : 'different';
          } catch (_) { return 'unknown'; }
          finally { clearTimeout(timer); }
        })()'''.replace('ORIGIN', json.dumps(credentials['origin'])).replace('ACCOUNT', json.dumps(credentials['account']))
        value = self.connection.call('Runtime.evaluate', {
            'expression': expression, 'awaitPromise': True, 'returnByValue': True,
        }, session)
        return value.get('result', {}).get('value', 'unknown')

    def open(self, kind, owner, login_url, credentials, active):
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'Another Blackboard page is still opening. Try again shortly.'}
        try:
            if self.closing or not active():
                return {'ok': False, 'message': 'Sign in to WhiteBoard again before opening this page.'}
            self.cancel.clear()
            created = False
            session = None
            try:
                name = self._start(kind, owner)
                if self.cancel.is_set() or not active():
                    return {'ok': False, 'message': 'Browser sign-in was cancelled.'}
                target = self.connection.call('Target.createTarget', {'url': login_url})['targetId']
                created = True
                session = self.connection.call('Target.attachToTarget', {'targetId': target, 'flatten': True})['sessionId']
                submitted = False
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline and not self.cancel.is_set() and active():
                    try:
                        state = self._login_step(session, credentials['origin'])
                        if state == 'page':
                            identity = self._account_matches(session, credentials)
                            if identity == 'match':
                                return {'ok': True, 'opened_with': name, 'managed': True}
                            if identity == 'different':
                                self.connection.call('Target.closeTarget', {'targetId': target})
                                return {'ok': False, 'message': 'The WhiteBoard browser is signed into a different Blackboard account. Close that browser window and try again.'}
                            break
                        if state == 'manual':
                            break
                        if state == 'form' and not submitted:
                            # One attempt only; never repeatedly submit a rejected password.
                            submitted = True
                            if self.cancel.is_set() or not active():
                                break
                            state = self._login_step(session, credentials['origin'],
                                credentials['username'], credentials['password'])
                            if state == 'manual':
                                break
                    except DevToolsError:
                        # A navigation can destroy the execution context between calls.
                        pass
                    self.cancel.wait(.25)
                if self.cancel.is_set() or not active():
                    return {'ok': False, 'message': 'Browser sign-in was cancelled.'}
                return {'ok': True, 'opened_with': name, 'managed': True,
                        'message': 'Complete sign-in in the WhiteBoard browser window. Your requested page will follow.'}
            except (OSError, ValueError, KeyError, DevToolsError):
                if not created:
                    self._dispose()
                return {'ok': False, 'unavailable': not created, 'message': 'Automatic browser sign-in could not finish. Use Built-in display or turn off automatic browser sign-in in Settings.'}
            finally:
                if session and self.connection:
                    try:
                        self.connection.call('Target.detachFromTarget', {'sessionId': session})
                    except (OSError, ValueError, DevToolsError):
                        pass
        finally:
            self.lock.release()


browser = Browser()
atexit.register(browser.close)
