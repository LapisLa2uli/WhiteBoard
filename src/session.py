"""Blackboard session that runs inside WhiteBoard's hidden WebView2 view.

The signed-in page fetches Learn JSON with the browser cookies. No Playwright.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any
from urllib.parse import urlparse

from blackboard.auth import ApiRequestError, AuthExpiredError, SessionError, SESSION_EXPIRED_MESSAGE, resolve_url, same_site

_origin_retry_until = {}

import host

_LINK_RE = re.compile(
    r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>")

_FETCH_JS = r"""
(() => {
  const key = __KEY__;
  window[key] = null;
  const urls = __URLS__;
  const accept = __ACCEPT__;
  const headers = { Accept: accept, "X-Requested-With": "XMLHttpRequest" };
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    const eq = trimmed.indexOf("=");
    if (eq < 0) continue;
    const keyName = trimmed.slice(0, eq).toLowerCase();
    if (keyName.includes("xsrf")) headers["X-Blackboard-XSRF"] = trimmed.slice(eq + 1);
  }
  const found = new Array(urls.length);
  const limit = __LIMIT__;
  let batchBytes = 0;
  let cursor = 0;
  async function run() {
    while (cursor < urls.length) {
      const index = cursor++;
      const url = urls[index];
      const controller = new AbortController();
      (window.__wbControllers ||= new Set()).add(controller);
      let timer = setTimeout(() => controller.abort(), 20000);
      const started = performance.now();
      let requests = 0, throttled = 0, retryAfter = 0, retries = 0;
      try {
        let res;
        for (let attempt = 0; attempt < 3; attempt++) {
          requests++; if (attempt) retries++;
          res = await fetch(url, { method: "GET", credentials: "include", headers, signal: controller.signal });
          if ([429, 503].includes(res.status)) throttled++;
          if (![429, 503].includes(res.status)) break;
          const retry = res.headers.get("retry-after");
          const parsed = retry != null && retry.trim() !== '' && Number.isFinite(Number(retry))
            ? Math.max(0, Number(retry)) : Math.max(0, (Date.parse(retry) - Date.now()) / 1000);
          const seconds = Number.isFinite(parsed) ? parsed : 2 ** attempt * (1 + Math.random() * .25);
          retryAfter = seconds;
          if (seconds > 8 || attempt === 2) break; // Python schedules long origin-wide waits.
          if (res.body) await res.body.cancel();
          clearTimeout(timer);
          await new Promise((resolve, reject) => {
            const delay = setTimeout(resolve, seconds * 1000);
            controller.signal.addEventListener('abort', () => {clearTimeout(delay); reject(new Error('Cancelled'));}, {once:true});
          });
          timer = setTimeout(() => controller.abort(), 20000);
        }
        const type = (res.headers.get("content-type") || "").toLowerCase();
        const binary = type.startsWith("image/") || type.startsWith("audio/") || type.startsWith("video/")
          || type.includes("octet-stream") || type.includes("pdf") || type.includes("zip");
        let text = "";
        if (!binary && res.body) {
          const reader = res.body.getReader(), decoder = new TextDecoder();
          const parts = []; let bytes = 0;
          try {
            while (true) {
              const part = await reader.read();
              if (part.done) break;
              bytes += part.value.byteLength; batchBytes += part.value.byteLength;
              if (bytes > 16 * 1024 * 1024 || batchBytes > 32 * 1024 * 1024)
                throw new Error('Response memory budget exceeded; refresh smaller course groups.');
              parts.push(decoder.decode(part.value, {stream:true}));
            }
            parts.push(decoder.decode()); text = parts.join('');
          } finally { await reader.cancel(); }
        } else if (res.body) {
          await res.body.cancel();
        }
        found[index] = { url, final_url: res.url, status: res.status, text, requests, throttled, retries,
          validators: {etag: res.headers.get('etag') || '', modified: res.headers.get('last-modified') || ''},
          retry_after: [429,503].includes(res.status) ? retryAfter : 0, elapsed_ms: performance.now() - started };
      } catch (err) {
        found[index] = { url, status: 0, text: "", error: String(err), requests, throttled, retries, elapsed_ms: performance.now() - started };
      } finally {
        clearTimeout(timer);
        window.__wbControllers.delete(controller);
      }
    }
  }
  const workers = [];
  for (let n = 0; n < Math.min(limit, Math.max(urls.length, 1)); n++) workers.push(run());
  Promise.all(workers).then(() => { window[key] = found; }).catch((err) => {
    window[key] = { error: String(err) };
  });
  return "started";
})()
"""


_METADATA_JS = r"""
(() => {
  const key = __KEY__, urls = __URLS__;
  window[key] = null;
  const found = new Array(urls.length);
  let cursor = 0;
  async function run() {
    while (cursor < urls.length) {
      const index = cursor++, url = urls[index];
      const started = Date.now();
      const controller = new AbortController();
      (window.__wbControllers ||= new Set()).add(controller);
      let timer = setTimeout(() => controller.abort(), 20000);
      let requests = 0, throttled = 0, retryAfter = 0, retries = 0;
      try {
        if (new URL(url).origin !== location.origin) throw new Error("External file metadata blocked");
        // The Learn attachment API rejects HEAD with a redirect lacking Location.
        // Its one-byte range response exposes the full length in Content-Range.
        const apiDownload = /\/attachments\/[^/]+\/download(?:[?]|$)/.test(url);
        const methods = apiDownload ? ["GET"] : ["HEAD", "GET"];
        let row;
        for (const method of methods) {
          let res;
          for (let attempt = 0; attempt < 3; attempt++) {
            requests++; if (attempt) retries++;
            res = await fetch(url, {method, credentials:"same-origin", mode:"same-origin",
              cache:"no-store", headers:method === "GET" ? {Range:"bytes=0-0"} : {},
              signal:controller.signal});
            if ([429, 503].includes(res.status)) throttled++;
            // Never read file bodies, including when a server ignores Range.
            if (res.body) await res.body.cancel();
            if (![429, 503].includes(res.status)) break;
            const raw = res.headers.get('retry-after');
            const parsed = raw != null && raw.trim() !== '' && Number.isFinite(Number(raw))
              ? Math.max(0, Number(raw)) : Math.max(0, (Date.parse(raw) - Date.now()) / 1000);
            const retry = Number.isFinite(parsed) ? parsed : 2 ** attempt * (1 + Math.random() * .25);
            retryAfter = retry;
            if (retry > 8 || attempt === 2) break;
            clearTimeout(timer);
            await new Promise((resolve, reject) => {
              const delay = setTimeout(resolve, retry * 1000);
              controller.signal.addEventListener('abort', () => {clearTimeout(delay); reject(new Error('Cancelled'));}, {once:true});
            });
            timer = setTimeout(() => controller.abort(), 20000);
          }
          const headers = {};
          for (const h of ["content-type", "content-length", "content-range", "content-encoding", "content-disposition"])
            headers[h] = res.headers.get(h);
          row = {url, final_url:res.url, status:res.status, headers};
          if ([429,503].includes(res.status) || method === "GET" || (res.status === 200 && /^[0-9]+$/.test(headers["content-length"] || ""))
              || [401, 403, 404].includes(res.status)) break;
        }
        found[index] = {...row, requests, throttled, retries, elapsed_ms: Date.now() - started, retry_after: row && [429,503].includes(row.status) ? retryAfter : 0};
      } catch (error) {
        found[index] = {url, status:0, requests, throttled};
      } finally {
        clearTimeout(timer);
        window.__wbControllers.delete(controller);
      }
    }
  }
  // Some Learn pages override Array.from with an older Prototype.js helper
  // that ignores the map callback. Start workers explicitly on those pages.
  const workers = [];
  for (let n = 0; n < Math.min(__LIMIT__, urls.length); n++) workers.push(run());
  Promise.all(workers).then(() => {window[key] = found;});
  return "started";
})()
"""


_STREAM_JS = r"""
(() => {
  const key = __KEY__, url = __URL__;
  const controller = new AbortController();
  (window.__wbControllers ||= new Set()).add(controller);
  const state = window[key] = {queue: [], done: false, error: "", controller};
  (async () => {
    try {
      const res = await fetch(url, {credentials:"include", signal:controller.signal});
      if (!res.ok) throw new Error(`Download failed (HTTP ${res.status})`);
      const final = new URL(res.url || url, url), original = new URL(url);
      if (final.origin !== original.origin || /\/webapps\/login|\/auth-provider|\/login(?:[/.]|$)/i.test(final.pathname)) {
        await res.body?.cancel(); throw new Error("Sign in again before downloading this file.");
      }
      const html = (res.headers.get("content-type") || "").toLowerCase().includes("text/html");
      const attachment = /\battachment\b/i.test(res.headers.get("content-disposition") || "") || /\/attachments\/[^/]+\/download$/i.test(final.pathname);
      if (html && !attachment) { await res.body?.cancel(); throw new Error("The server returned a web page instead of a downloadable attachment. Open it in Blackboard."); }
      const reader = res.body.getReader();
      let first = true;
      while (true) {
        const {value,done} = await reader.read();
        if (done) break;
        if (first && html) {
          const prefix = new TextDecoder().decode(value.subarray(0, 65536));
          if (/id\s*=\s*["']loginForm["']|name\s*=\s*["']password["']/i.test(prefix)) {
            await reader.cancel(); throw new Error("Sign in again before downloading this file.");
          }
        }
        first = false;
        for (let pos=0; pos<value.length; pos+=65536) {
          while (state.queue.length >= 4) {
            if (controller.signal.aborted) throw new Error("Download cancelled.");
            await new Promise(r=>setTimeout(r,15));
          }
          const part=value.subarray(pos, pos+65536);
          let binary="";
          for (let i=0;i<part.length;i+=8192) binary+=String.fromCharCode(...part.subarray(i,i+8192));
          state.queue.push(btoa(binary));
        }
      }
    } catch(error) { state.error=String(error); }
    finally { state.done=true; window.__wbControllers.delete(controller); }
  })();
  return true;
})()
"""


class WebSession:
    """Enough of BlackboardSession for fetch_snapshot and course-file indexing."""

    def __init__(self, base_url: str, on_progress=None) -> None:
        from accounts import school_origin
        self.base_url = school_origin(base_url)
        self.user = {}
        self.on_progress = on_progress
        self.logged_in = False
        self.auth_expired = False
        self.cancel_event = None
        # Normal-refresh native trials favored 40 API / 32 HTML requests.
        # See docs/research/concurrency-benchmark.md. Throttling halves the shared ceiling.
        self.concurrency = 40
        self.grade_batch_size = 32
        self.html_batch_size = 32
        self.assignment_batch_size = 32
        self.metadata_concurrency = 24
        self._responses = {}
        self.network_errors = []
        self.request_warnings = []
        self.failed_file_courses = set()
        self.metrics = {"requests": 0, "cache_hits": 0, "batches": 0}
        self._seen_requests = set()
        self._response_bytes = 0

    @staticmethod
    def request_class(url):
        path = urlparse(url).path.lower()
        if re.search(r'/users/me$', path): return 'identity'
        if 'calendar' in path: return 'deadlines'
        if 'grade' in path: return 'grades'
        if 'memberships' in path or path.endswith('/courses'): return 'course_listing'
        if 'contents' in path:
            if path.endswith('/contents') or path.endswith('/children'): return 'revision_check'
            return 'content_detail'
        if 'assignment' in path or 'assessment' in path: return 'assignment_page'
        if '/webapps/' in path: return 'course_page'
        return 'other'

    def _record_requests(self, rows, *, category=None):
        classes = self.metrics.setdefault('classes', {})
        for row in rows:
            name = category or self.request_class(row.get('url', ''))
            totals = classes.setdefault(name, dict(requests=0, retries=0, failures=0, elapsed_ms=0, repeated_urls=0))
            count = int(row.get('requests') or 1)
            totals['requests'] += count
            totals['retries'] += int(row.get('retries') or 0)
            totals['failures'] += int(bool(row.get('error')) or not 200 <= int(row.get('status') or 0) < 300)
            totals['elapsed_ms'] = round(totals['elapsed_ms'] + float(row.get('elapsed_ms') or 0), 2)
            key = (name, row.get('url'))
            totals['repeated_urls'] += int(key in self._seen_requests)
            self._seen_requests.add(key)

    def _check_cancelled(self):
        if self.auth_expired:
            raise AuthExpiredError(SESSION_EXPIRED_MESSAGE)
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise SessionError("Refresh cancelled.")

    def abort(self):
        try:
            host.eval_js("(window.__wbControllers || []).forEach(c => c.abort())", timeout=3)
        except Exception:
            pass

    def _tell(self, message: str, progress: float | None = None) -> None:
        self._check_cancelled()
        host.set_title(f"WhiteBoard — {message}")
        if self.on_progress:
            self.on_progress(message, progress)

    def prepare(self) -> None:
        self._tell("Preparing Blackboard…", 0.03)
        host.wait_browser()
        self.navigate(self.base_url)

    def navigate(self, target: str) -> str:
        url = resolve_url(self.base_url, target)
        self._tell("Opening Blackboard…", 0.05)
        host.navigate_bb(url)
        time.sleep(0.8)
        deadline = time.time() + 45
        last = ""
        last_error = ""
        while time.time() < deadline:
            self._check_cancelled()
            try:
                href = host.eval_js("location.href", timeout=15)
            except Exception as exc:
                last_error = str(exc)
                time.sleep(0.5)
                continue
            last = href if isinstance(href, str) else ""
            host_name = urlparse(last).hostname or ""
            if host_name and host_name not in {"127.0.0.1", "localhost"}:
                return last
            time.sleep(0.3)
        detail = last or last_error or "the page did not load"
        raise SessionError(f"Could not open Blackboard ({detail}).")

    def login(self, username: str, password: str) -> None:
        host.wait_browser()
        host.clear_cookies()
        self.prepare()
        self._tell("Waiting for the Blackboard sign-in form…", 0.06)
        # Consent and identity-provider pages remain under the user's control.
        deadline = time.time() + 25
        filled = None
        while time.time() < deadline:
            self._check_cancelled()
            filled = self._submit_login(username, password)
            if isinstance(filled, dict) and filled.get("external"):
                return self.interactive_login(username, prepared=True)
            if isinstance(filled, dict) and filled.get("found"):
                break
            if self._me_ok():
                self._verify_user(username)
                self.logged_in = True
                self._tell("Signed in.", 0.12)
                return
            time.sleep(0.5)
        if not isinstance(filled, dict) or not filled.get("found"):
            href = filled.get("href") if isinstance(filled, dict) else ""
            raise SessionError(
                "Could not find the Blackboard username and password fields."
                + (f" The page is {href}." if href else "")
            )
        self._tell("Signing in…", 0.1)
        deadline = time.time() + 40
        while time.time() < deadline:
            self._check_cancelled()
            if self._me_ok():
                self._verify_user(username)
                self.logged_in = True
                self._tell("Signed in.", 0.12)
                return
            notice = self._login_notice()
            if notice:
                raise SessionError(notice)
            time.sleep(0.6)
        try:
            href = host.eval_js("location.href", timeout=8)
        except Exception:
            href = ""
        raise SessionError(
            "Sign-in did not finish. Check the username, password, and school URL."
            + (f" The browser stopped at {href}." if href else "")
        )

    def interactive_login(self, username, prepared=False):
        if not prepared:
            host.wait_browser()
            host.clear_cookies()
            self.prepare()
        host.show_login()
        self._tell("Complete school sign-in in the browser window…", .08)
        try:
            deadline = time.time() + 180
            while time.time() < deadline:
                self._check_cancelled()
                if self._me_ok():
                    self._verify_user(username)
                    self.logged_in = True
                    return
                time.sleep(1)
            raise SessionError("School sign-in timed out. Try again.")
        finally:
            host.hide_login()

    def _dismiss_consent(self) -> None:
        host.eval_js(
            """(() => {
              const agree = document.querySelector('#agree_button');
              if (agree) { agree.click(); return true; }
              const button = [...document.querySelectorAll('button, input[type="button"], input[type="submit"]')]
                .find((el) => /确定|同意|OK|Accept/i.test(el.innerText || el.value || ''));
              if (button) { button.click(); return true; }
              return false;
            })()""",
            timeout=10,
        )

    def _submit_login(self, username: str, password: str):
        script = (
            "(() => {"
            f"const expectedOrigin = {json.dumps(self.base_url)};"
            "if (location.origin !== expectedOrigin) return {found:false, external:true};"
            f"const userName = {json.dumps(username)};"
            f"const secret = {json.dumps(password)};"
            """
            const user = document.querySelector('input#user_id, input[name="user_id"], input[name="username"]');
            const pass = document.querySelector('input#password, input[name="password"]');
            if (!user || !pass) return { found: false, href: location.href };
            user.focus();
            user.value = userName;
            pass.focus();
            pass.value = secret;
            user.dispatchEvent(new Event('input', { bubbles: true }));
            pass.dispatchEvent(new Event('input', { bubbles: true }));
            const submit = document.querySelector('#entry-login, input[name="login"][type="submit"]');
            if (submit) submit.click();
            else if (pass.form) pass.form.submit();
            return { found: true, href: location.href };
            })()"""
        )
        try:
            return host.eval_js(script, timeout=12)
        except Exception as exc:
            return {"found": False, "href": str(exc)}

    def _login_notice(self) -> str:
        try:
            text = host.eval_js(
                """(() => {
                  const nodes = document.querySelectorAll('#loginErrorMessage, .loginError, #loginForm .error');
                  for (const node of nodes) {
                    const text = (node.innerText || '').replace(/\\s+/g, ' ').trim();
                    if (text) return text;
                  }
                  return '';
                })()""",
                timeout=8,
            )
        except Exception:
            return ""
        return text if isinstance(text, str) else ""

    def _page_logged_in(self) -> bool:
        try:
            href = host.eval_js("location.href", timeout=8)
        except Exception:
            return False
        if not isinstance(href, str):
            return False
        lower = href.lower()
        if any(part in lower for part in ("/webapps/login", "/auth-provider", "/cas/", "/sso")):
            return False
        return any(part in lower for part in ("/ultra", "/webapps/portal", "/webapps/bb-social-learning"))

    def _me_ok(self) -> bool:
        try:
            me = self.get_json("/learn/api/v1/users/me")
        except Exception:
            return False
        if isinstance(me, dict) and (me.get("id") or me.get("uuid")):
            self.user = me
            return True
        return False

    @staticmethod
    def _login_response(row):
        final = str(row.get('final_url') or '').lower()
        text = str(row.get('text') or '').lower()
        return ('/webapps/login' in final or '/auth-provider' in final
                or bool(re.search(r'id\s*=\s*[\"\']loginform[\"\']', text)))

    def require_authenticated(self):
        """Verify identity without interpreting outages or course denial as logout."""
        url = resolve_url(self.base_url, '/learn/api/v1/users/me')
        row = self._fetch_batch([url], 'application/json')[0]
        self._record_requests([row], category='identity')
        self.metrics['requests'] += int(row.get('requests') or 1)
        self.metrics['batches'] += 1
        status = int(row.get('status') or 0)
        if status in (401, 403) or self._login_response(row):
            self.auth_expired = True
            raise AuthExpiredError(SESSION_EXPIRED_MESSAGE)
        try:
            user = json.loads(row.get('text') or '')
        except (ValueError, TypeError):
            user = None
        if status != 200 or not isinstance(user, dict) or not (user.get('id') or user.get('uuid')):
            raise SessionError('Could not verify the school session. Check your connection and try again.')
        self.user = user
        self.logged_in = True

    def _verify_user(self, username):
        actual = str(self.user.get("userName") or self.user.get("username") or "")
        if not actual or actual.casefold() != username.strip().casefold():
            host.clear_cookies()
            raise SessionError("The signed-in account does not match the requested username. Sign in again.")

    def iter_bytes(self, path):
        import base64
        import secrets
        url = resolve_url(self.base_url, path).replace("/.learn/", "/learn/")
        if not same_site(self.base_url, url) or urlparse(url).scheme != 'https':
            raise SessionError("Downloads must come from the HTTPS school address.")
        key = 'wb' + secrets.token_hex(8)
        host.eval_js(_STREAM_JS.replace('__KEY__', json.dumps(key)).replace('__URL__', json.dumps(url)))
        deadline = time.monotonic() + 60
        try:
            while True:
                self._check_cancelled()
                value = host.eval_js(f"(() => {{ const s=window[{json.dumps(key)}]; return {{chunks:s.queue.splice(0,4),done:s.done,error:s.error}}; }})()")
                if value.get('error'):
                    if 'Sign in again' in value['error'] or 'web page instead' in value['error']:
                        self.require_authenticated()
                    raise SessionError(value['error'])
                chunks = value.get('chunks') or []
                for chunk in chunks:
                    deadline = time.monotonic() + 60
                    yield base64.b64decode(chunk, validate=True)
                if value.get('done') and not chunks:
                    break
                if time.monotonic() > deadline:
                    raise SessionError('Download stalled for 60 seconds.')
                if not chunks:
                    time.sleep(.03)
        finally:
            host.eval_js(f"(() => {{ const s=window[{json.dumps(key)}]; if(s)s.controller.abort(); delete window[{json.dumps(key)}]; }})()",timeout=5)

    def download_to(self, path, output):
        for chunk in self.iter_bytes(path):
            output.write(chunk)

    def get_json(self, path: str) -> Any:
        url = resolve_url(self.base_url, path).replace("/.learn/", "/learn/")
        if not same_site(self.base_url, url):
            raise SessionError(f"Refusing to request a different site: {url}")
        row = self._fetch([url])[0]
        status = int(row.get("status") or 0)
        if row.get("error"):
            raise ApiRequestError(0, url, str(row.get("error")))
        if status >= 400:
            raise ApiRequestError(status, url)
        text = row.get("text") or ""
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ApiRequestError(status, url, "Response was not JSON") from exc

    def get_json_many(self, paths: list[str]) -> list[dict[str, Any]]:
        targets = []
        for raw in paths:
            url = resolve_url(self.base_url, raw).replace("/.learn/", "/learn/")
            if same_site(self.base_url, url):
                targets.append(url)
        parsed: list[dict[str, Any]] = []
        for row in self._fetch(targets):
            text = row.get("text") or ""
            data = None
            if text:
                try:
                    data = json.loads(text)
                except json.JSONDecodeError:
                    row["error"] = "Response was not complete JSON"
                    if 200 <= int(row.get("status") or 0) < 300:
                        row["status"] = 0
                        self.request_warnings.append("Invalid JSON response")
            parsed.append(
                {"url": row.get("url") or "", "status": int(row.get("status") or 0), "data": data, "error": row.get("error", "")}
            )
        return parsed

    def get_file_metadata_many(self, paths: list[str]) -> dict[str, int | None]:
        """Metadata-only, same-origin requests. Return None for unknown lengths."""
        import secrets
        from blackboard.file_sizes import size_from_headers
        origin = urlparse(self.base_url)
        targets = {}
        for path in paths:
            url = resolve_url(self.base_url, path)
            parsed = urlparse(url)
            if (parsed.scheme == 'https' and parsed.netloc.lower() == origin.netloc.lower()
                    and not parsed.username and not parsed.password):
                targets[path] = url
        urls = list(dict.fromkeys(targets.values()))
        found = {}
        start = 0
        while start < len(urls):
            self._check_cancelled()
            limit = min(self.concurrency, self.metadata_concurrency)
            chunk = urls[start:start + limit]
            self._tell(f'Checking file sizes {start + 1}–{start + len(chunk)} of {len(urls)}…',
                       .73 + .015 * (start + len(chunk)) / max(len(urls), 1))
            key = 'wbmeta' + secrets.token_hex(4)
            script = (_METADATA_JS.replace('__KEY__', json.dumps(key))
                      .replace('__URLS__', json.dumps(chunk)).replace('__LIMIT__', str(limit)))
            start += len(chunk)
            try:
                rows = self._run_batch_script(script, key)
            except SessionError:
                self._check_cancelled()
                rows = []
            self._check_cancelled()
            self.metrics['batches'] += 1
            count = sum(int(r.get('requests') or 1) for r in rows)
            self.metrics['requests'] += count
            self.metrics['metadata_requests'] = self.metrics.get('metadata_requests', 0) + count
            self._record_requests(rows, category='unknown_size')
            throttled = sum(int(row.get('throttled') or 0) for row in rows)
            self.metrics['throttled_attempts'] = self.metrics.get('throttled_attempts', 0) + throttled
            if throttled or any(int(row.get('status') or 0) in (429, 503) for row in rows):
                self.concurrency = max(4, self.concurrency // 2)
            for row in rows:
                found[row.get('url')] = size_from_headers(row, self.base_url)
        return {path: found.get(url) for path, url in targets.items()}

    def get_html_documents(self, urls: list[str]) -> list[dict[str, Any]]:
        targets = [resolve_url(self.base_url, raw) for raw in urls if same_site(self.base_url, resolve_url(self.base_url, raw))]
        documents = []
        for row in self._fetch(targets, accept="text/html,application/xhtml+xml"):
            documents.append(
                {
                    "url": row.get("url") or "",
                    "status": int(row.get("status") or 0),
                    "html": row.get("text") or "",
                }
            )
        return documents

    def read_mygrades_pages(self, urls: list[str]) -> list[dict[str, Any]]:
        return [{"url": resolve_url(self.base_url, raw), "rows": [], "html": ""} for raw in urls]

    def check_submission_pages(self, urls: list[str]) -> list[dict[str, Any]]:
        rows = []
        for document in self.get_html_documents(urls):
            html = document.get("html") or ""
            title = ""
            match = re.search(r'id=["\']pageTitleText["\'][^>]*>(.*?)</span>', html, re.I | re.S)
            if match:
                title = _TAG_RE.sub(" ", match.group(1))
                title = " ".join(title.split())
            submitted = bool(
                re.search(r"复查提交历史记录|复查测试提交|复查测试结果|查看提交收据", title)
                or re.search(r"review submission history|review test submission|submission receipt", title, re.I)
                or re.search(r'id=["\']currentAttempt_attemptFile_', html)
                or re.search(r"/webapps/assignment/download\?[^\"' ]*attempt_id=_", html)
            )
            rows.append({"url": document.get("url") or "", "title": title, "submitted": submitted})
        return rows

    def crawl_html_links(self, urls: list[str]) -> list[dict[str, str]]:
        found: list[dict[str, str]] = []
        for document in self.get_html_documents(urls):
            html = document.get("html") or ""
            source = document.get("url") or ""
            for match in _LINK_RE.finditer(html):
                text = " ".join(_TAG_RE.sub(" ", match.group(2)).split())
                found.append({"href": match.group(1), "text": text, "source": source})
        return found

    def harvest_learn_json(self, paths: tuple[str, ...] | None = None) -> list[tuple[str, Any]]:
        for path in paths or ("/ultra/course",):
            try:
                self.navigate(path)
                time.sleep(0.6)
            except Exception:
                continue
        found: list[tuple[str, Any]] = []
        for path in (
            "/learn/api/v1/users/me",
            "/learn/api/v1/users/me/memberships?expand=course",
            "/learn/api/v1/users/me/courses",
            "/learn/api/v1/calendars/dueDateCalendarItems",
            "/learn/api/v1/users/me/grades",
        ):
            try:
                payload = self.get_json(path)
            except Exception:
                continue
            if payload:
                found.append((resolve_url(self.base_url, path), payload))
        return found

    def _fetch(self, urls: list[str], accept: str = "application/json") -> list[dict[str, Any]]:
        self._check_cancelled()
        pending = list(dict.fromkeys(url for url in urls if (url, accept) not in self._responses))
        self.metrics['cache_hits'] += len(urls) - len(pending)
        found = {url: self._responses[(url, accept)] for url in urls if (url, accept) in self._responses}
        offset = 0
        while offset < len(pending):
            batch = pending[offset:offset+self.concurrency]
            offset += len(batch)
            rows = self._fetch_batch(batch, accept)
            self._record_requests(rows)
            if self.logged_in and any(int(row.get('status') or 0) == 401 or self._login_response(row) for row in rows):
                self.require_authenticated()
            self.metrics['batches'] += 1
            self.metrics['requests'] += sum(int(row.get('requests') or 1) for row in rows)
            throttled = sum(int(row.get('throttled') or 0) for row in rows)
            self.metrics['throttled_attempts'] = self.metrics.get('throttled_attempts', 0) + throttled
            for row in rows:
                found[row['url']] = row
                status = int(row.get('status') or 0)
                if 200 <= status < 300 and not row.get('error') and not re.search(r"/users/me(?:[?]|$)", row["url"]):
                    # Bound the per-refresh response cache as well as each batch.
                    size = len(row.get('text') or '') * 2
                    while self._responses and self._response_bytes + size > 64 * 1024 * 1024:
                        oldest = next(iter(self._responses))
                        self._response_bytes -= len(self._responses.pop(oldest).get('text') or '') * 2
                    self._responses[(row['url'], accept)] = row
                    self._response_bytes += size
                elif status == 0 or status >= 500 or status == 429:
                    self.request_warnings.append(str(row.get('error') or f'HTTP {status}'))
            if throttled or any(int(r.get('status') or 0) in (429,503) for r in rows):
                self.concurrency = max(4, self.concurrency // 2)
        return [self._responses.get((url,accept)) or found.get(url) or {'url':url,'status':0,'error':'No response'} for url in urls]

    def _fetch_batch(self, urls: list[str], accept: str) -> list[dict[str, Any]]:
        self._check_cancelled()
        if not urls:
            return []
        import secrets

        key = "wb" + secrets.token_hex(4)
        script = (
            _FETCH_JS.replace("__KEY__", json.dumps(key))
            .replace("__URLS__", json.dumps(urls))
            .replace("__ACCEPT__", json.dumps(accept))
            .replace("__LIMIT__", str(self.concurrency))
        )
        return self._run_batch_script(script, key)

    def _run_batch_script(self, script: str, key: str) -> list[dict[str, Any]]:
        totals = {}
        completed = {}
        order = []
        for attempt in range(3):
            self._wait_for_origin()
            rows = self._execute_batch_script(script, key)
            if not order:
                order = [row['url'] for row in rows]
            pending = []
            wait = 0
            for row in rows:
                url = row['url']
                counts = totals.setdefault(url, [0, 0, 0, 0])
                counts[0] += int(row.get('requests') or 1)
                counts[1] += int(row.get('throttled') or 0)
                counts[2] += float(row.get('elapsed_ms') or 0)
                counts[3] += int(row.get('retries') or 0) + int(attempt > 0)
                row.update(requests=counts[0], throttled=counts[1], elapsed_ms=counts[2], retries=counts[3])
                completed[url] = row
                delay = float(row.get('retry_after') or 0)
                if row.get('status') in (429,503) and delay > 0:
                    pending.append(url)
                    wait = max(wait, delay)
            if wait:
                _origin_retry_until[self.base_url] = max(_origin_retry_until.get(self.base_url, 0), time.time() + wait)
                self.concurrency = max(4, self.concurrency // 2)
            if not pending or attempt == 2:
                return [completed[url] for url in order]
            # Only retry deferred URLs, retaining successful responses and counts.
            previous_urls = json.dumps([row['url'] for row in rows])
            script = script.replace('urls = ' + previous_urls, 'urls = ' + json.dumps(pending), 1)
        return []

    def _wait_for_origin(self):
        announced = False
        while time.time() < _origin_retry_until.get(self.base_url, 0):
            self._check_cancelled()
            if not announced:
                until = time.strftime('%H:%M:%S', time.localtime(_origin_retry_until[self.base_url]))
                self._tell(f'Blackboard asked us to wait until {until}. You can keep browsing or cancel.')
                announced = True
            time.sleep(.1)

    def _execute_batch_script(self, script: str, key: str) -> list[dict[str, Any]]:
        host.eval_js(script, timeout=20)
        deadline = time.time() + 45
        delay = .03
        while time.time() < deadline:
            self._check_cancelled()
            value = host.eval_js(f"window[{json.dumps(key)}]", timeout=25)
            if value is None:
                time.sleep(delay)
                delay = min(.2, delay * 1.4)
                continue
            host.eval_js(f"window[{json.dumps(key)}] = null", timeout=8)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
            if isinstance(value, dict) and value.get("error"):
                raise SessionError(str(value["error"]))
            raise SessionError("Blackboard did not return a page result.")
        raise SessionError("Blackboard did not answer.")
