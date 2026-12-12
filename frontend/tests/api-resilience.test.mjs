import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {api} from '../src/lib/api.js'

function setup(fetcher, cookie = 'csrf_access_token=csrf-a; csrf_refresh_token=csrf-r') {
  const events = []
  globalThis.document = {cookie}
  globalThis.fetch = fetcher
  globalThis.window = {dispatchEvent(event) { events.push(event.type) }}
  return events
}

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status, headers: {'content-type': 'application/json'}
  })
}

test('expired access cookie refreshes once, retries GET, and does not cache resolved user data', async () => {
  const calls = []
  setup(async (url, options) => {
    calls.push({url, options})
    if (url === '/api/v1/auth/refresh') return json({ok: true})
    if (calls.length === 1) return json({error:{message:'Expired'}}, 401)
    return json({items: [1]})
  })
  assert.deepEqual(await api('properties'), {items:[1]})
  assert.equal(calls.length, 3)
  assert.equal(calls[1].url, '/api/v1/auth/refresh')
  assert.equal(calls[1].options.method, 'POST')
  assert.equal(calls[1].options.headers['X-CSRF-TOKEN'], 'csrf-r')
  assert.equal(calls[1].options.credentials, 'same-origin')
  assert.equal(calls[1].options.cache, 'no-store')
  await api('properties')
  assert.equal(calls.length, 4, 'A second read must refetch private data')
})

test('invalid refresh token surfaces a session-expired event and never loops', async () => {
  let calls = 0
  const events = setup(async () => {
    calls += 1
    return json({error:{message:'Sign in again'}}, 401)
  }, 'csrf_access_token=csrf-a')
  await assert.rejects(api('dashboard'), /Sign in again/)
  assert.equal(calls, 1, 'No refresh request when cookie is absent')
  assert.deepEqual(events, ['kats:session-expired'])
})

test('aborted navigation requests remain cancellations, not network errors', async () => {
  setup(async (_url, options) => {throw options.signal.reason})
  const controller = new AbortController()
  controller.abort()
  await assert.rejects(api('properties', {signal: controller.signal}),
    error => error instanceof DOMException && error.name === 'AbortError')
})

test('timeout and other network failures remain user-readable without leaking internals', async () => {
  setup(async () => { throw new DOMException('sensitive path', 'TimeoutError') })
  await assert.rejects(api('properties'), /Request timed out/)
  setup(async () => { throw new Error('SQL password:secret') })
  await assert.rejects(api('properties'), /Unable to connect/)
})

test('GETs with distinct request headers are not incorrectly coalesced', async () => {
  let calls = 0
  setup(async () => { calls++; return json({count:calls}) })
  const [a, b] = await Promise.all([
    api('properties', {headers: {'X-Use':'one'}}),
    api('properties', {headers: {'X-Use':'two'}}),
  ])
  assert.deepEqual([a.count, b.count], [1,2])
  assert.equal(calls, 2)
})

test('huge untrusted server errors are replaced with bounded generic messages', async () => {
  setup(async () => json({error:{message:'x'.repeat(301)}}, 500))
  await assert.rejects(api('properties'), /Request failed \(500\)/)
})


test('safe GET retries transient 503 twice but never replays a write', async () => {
  let reads = 0
  setup(async () => {
    reads++
    return reads < 3 ? json({error:{message:'Temporarily unavailable'}}, 503) :
      json({items:[42]})
  })
  assert.deepEqual(await api('properties'), {items:[42]})
  assert.equal(reads, 3)
  let writes = 0
  setup(async () => {
    writes++
    throw new Error('connection dropped after server may have committed')
  })
  await assert.rejects(api('maintenance', {
    method:'POST', body:JSON.stringify({title:'Unsafe retry'})
  }), /Unable to connect/)
  assert.equal(writes, 1, 'Mutations must never be automatically replayed')
})

test('static offline worker caches no private API, documents or authenticated HTML', () => {
  const worker = readFileSync(new URL('../public/sw.js', import.meta.url),'utf8')
  assert.match(worker,/url\.pathname\.startsWith\('\/api\/'\)/)
  assert.match(worker,/request\.mode === 'navigate'/)
  assert.match(worker, /const SHELL = \['\/offline.html', '\/offline-reconnect.js'\]/)
  assert.doesNotMatch(worker, /\.put\(request|MAX_ASSETS/)
})


test('anonymous auth bootstrap does not attempt refresh or emit a session-expired event', async () => {
  const calls = []
  const events = setup(async url => {
    calls.push(url)
    return json({error:{message:'Authentication required'}}, 401)
  }, '')
  await assert.rejects(api('auth/me'), /Authentication required/)
  assert.deepEqual(calls, ['/api/v1/auth/me'])
  assert.deepEqual(events, [])
})

test('a late anonymous auth check cannot clear a successful OWNER or TENANT login', async () => {
  for (const role of ['OWNER', 'TENANT']) {
    let cookieValue = ''
    let releaseAnonymousProbe
    let signalStarted
    const started = new Promise(resolve => { signalStarted = resolve })
    const calls = []
    const events = []
    globalThis.document = {
      get cookie() { return cookieValue }
    }
    globalThis.window = {
      dispatchEvent(event) { events.push(event.type) }
    }
    globalThis.fetch = async (url, options) => {
      calls.push(url)
      if (url === '/api/v1/auth/me' &&
          calls.filter(value => value === '/api/v1/auth/me').length === 1) {
        signalStarted()
        return new Promise(resolve => {
          releaseAnonymousProbe = () => resolve(json({
            error:{message:'Authentication required'}
          }, 401))
        })
      }
      if (url === '/api/v1/auth/login') {
        cookieValue = 'csrf_access_token=' + role + '-access; csrf_refresh_token=' + role + '-refresh'
        return json({user:{id:role, role}})
      }
      if (url === '/api/v1/auth/me') return json({user:{id:role, role}})
      return json({error:{message:'Unexpected request: ' + url}}, 500)
    }

    const bootstrap = api('auth/me')
    await started
    const login = await api('auth/login', {
      method:'POST',
      body:JSON.stringify({email:role.toLowerCase() + '@kats.test', password:'valid-test-password'})
    })
    assert.equal(login.user.role, role)
    releaseAnonymousProbe()
    assert.deepEqual(await bootstrap, {user:{id:role, role}})
    assert.equal(calls.filter(value => value === '/api/v1/auth/me').length, 2)
    assert.equal(calls.includes('/api/v1/auth/refresh'), false)
    assert.deepEqual(events, [])
  }
})

test('ordinary GET failures remain local and carry safe endpoint diagnostics', async () => {
  const events = setup(async () => json({error:{message:'Database unavailable'}}, 503));
  await assert.rejects(api('dashboard'), error => {
    assert.equal(error.httpStatus, 503);
    assert.equal(error.apiPath, 'dashboard');
    assert.equal(typeof error.requestId, 'string');
    assert.equal(error.message, 'Database unavailable');
    return true;
  });
  assert.deepEqual(events, [], 'a failed GET must not broadcast a global workspace failure');
});

test('network failures identify the relative API endpoint without exposing request secrets', async () => {
  setup(async () => { throw new Error('private connection string'); });
  await assert.rejects(api('tenant/dashboard'), error => {
    assert.equal(error.apiPath, 'tenant/dashboard');
    assert.equal(error.failureKind, 'network');
    assert.equal(error.message, 'Unable to connect. Check your network and try again.');
    assert.equal(error.message.includes('private connection string'), false);
    return true;
  });
});
