const fs = require('fs'), vm = require('vm'), assert = require('assert');
const source = fs.readFileSync('static/app.js', 'utf8').replace(/boot\(\);/, '');

async function startup({ saved, response = {}, failure = false, hidden = false, hash = '' }) {
  const calls = [], frames = [], listeners = {};
  let release;
  const session = new Promise(resolve => { release = resolve; });
  const app = {
    get innerHTML() { return frames.at(-1) || ''; },
    set innerHTML(value) { frames.push(value); },
  };
  const c = vm.createContext({
    window: { addEventListener: (name, cb) => { listeners[name] = cb; } },
    document: { hidden, body: { style: {} }, addEventListener() {},
      getElementById: id => id === 'app' ? app : null },
    location: {
      get hash() { return hash; },
      set hash(value) { hash = value.startsWith('#') ? value : '#' + value; },
    }, console, setTimeout, clearTimeout, setInterval() {}, Date,
    request: async path => {
      calls.push(path);
      if (path === '/api/state') return saved;
      assert.equal(path, '/api/session');
      await session;
      if (failure) throw Error('Network unavailable');
      return response;
    },
  });
  vm.runInContext(source, c);
  vm.runInContext(`
    api=request; bindOnce=()=>{};
    shellFrame=()=>'<div id="shell">Dashboard</div>';
    paintChrome=paintFilterChrome=paintCourses=paintFilterDialog=paintPage=tickCountdowns=()=>{};
  `, c);
  const pending = vm.runInContext('boot()', c);
  await new Promise(setImmediate);
  if (saved.has_snapshot && !saved.auth_required && !saved.offline) {
    assert.deepEqual(calls, ['/api/state', '/api/session']);
    assert.equal(frames.length, 0, 'No page is painted before the session check completes');
    assert(!listeners.hashchange, 'Old hashes cannot display a dashboard during startup');
  } else {
    assert.deepEqual(calls, ['/api/state'], 'Signed-out and offline launches need no session request');
  }
  release();
  await pending;
  // Dispatch the hash event a real browser emits after boot selects the route.
  listeners.hashchange();
  return { frames, route: vm.runInContext('route', c) };
}

(async () => {
  for (const hidden of [false, true]) {
    for (const hash of ['', '#/home', '#/contents', '#/login']) {
      const result = await startup({ saved: { has_snapshot: true },
        response: { auth_required: true }, hidden, hash });
      assert.equal(result.route, '/login');
      assert(result.frames.every(html => html.includes('id="login-form"')),
        'An expired launch must never paint the dashboard');
    }
  }
  for (const saved of [{ has_snapshot: false }, { has_snapshot: true, auth_required: true }]) {
    const result = await startup({ saved, hash: '#/home' });
    assert.equal(result.route, '/login');
    assert(result.frames.every(html => html.includes('id="login-form"')));
  }
  for (const options of [
    { response: { auth_required: false } },
    { response: { unavailable: true } },
    { failure: true },
    { saved: { has_snapshot: true, offline: true } },
  ]) {
    const result = await startup({ saved: { has_snapshot: true }, ...options });
    assert.equal(result.route, '/home');
    assert(result.frames.every(html => html.includes('id="shell"')));
  }
  console.log('Startup routing: expired/hidden/deep-link launches never paint the dashboard; valid, offline and network-failure behavior preserved.');
})().catch(error => { console.error(error); process.exitCode = 1; });
