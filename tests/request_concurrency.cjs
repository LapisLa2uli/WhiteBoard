const assert = require('assert'), fs = require('fs'), vm = require('vm');
const {performance} = require('perf_hooks');
const source = fs.readFileSync('src/session.py','utf8').match(/_FETCH_JS = r"""([\s\S]*?)"""/)[1];
(async () => {
  let active = 0, peak = 0;
  const attempts = new Map();
  const c = vm.createContext({window:{}, document:{cookie:''}, AbortController, TextDecoder, performance, setTimeout, clearTimeout,
    fetch: async (url, options) => {
      assert.equal(options.method, 'GET');
      active++; peak = Math.max(peak, active);
      await new Promise(resolve => setTimeout(resolve, 5));
      active--;
      const attempt = (attempts.get(url) || 0) + 1;
      attempts.set(url, attempt);
      return {url, status: url.endsWith('/retry') && attempt === 1 ? 429 : 200,
        headers:{get: key => key === 'retry-after' ? '0.001' : 'application/json'},
        body: new ReadableStream({start(controller){controller.enqueue(new TextEncoder().encode('{}'));controller.close();}})};
    },
  });
  const urls = ['retry', 'a', 'b', 'c', 'd', 'e'].map(path => 'https://school.example/' + path);
  vm.runInContext(source.replace('__KEY__','"result"').replace('__URLS__',JSON.stringify(urls))
    .replace('__ACCEPT__','"application/json"').replace('__LIMIT__','2'), c);
  for(let i=0; !c.window.result && i<100; i++) await new Promise(resolve => setTimeout(resolve, 5));
  const rows = c.window.result;
  assert(rows && rows.length === urls.length);
  assert.deepEqual(Array.from(rows, row => row.url), urls);
  assert.equal(peak, 2);
  assert(rows.every(row => row.status === 200 && row.elapsed_ms > 0));
  assert.equal(rows[0].requests, 2);
  assert.equal(rows[0].throttled, 1);
  assert.equal(rows.reduce((sum, row) => sum + row.requests, 0), 7);
  assert.equal(c.window.__wbControllers.size, 0);
  console.log('Request concurrency: bounded workers, ordered complete results and recovered-throttle telemetry passed.');
})().catch(error => { console.error(error); process.exitCode = 1; });
