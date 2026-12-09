import assert from 'node:assert/strict'
import test from 'node:test'
import { request } from '../src/api.ts'

test('GET keeps the shared session cookie and makes no CSRF request', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ items: [] }))
  assert.deepEqual(await request('/api/v1/admin/posts'), { items: [] })
  assert.equal(fetch.mock.callCount(), 1)
  assert.equal(fetch.mock.calls[0].arguments[1].credentials, 'same-origin')
})

test('each mutation uses a token fetched for the current session', async t => {
  let tokens = 0
  const fetch = t.mock.method(globalThis, 'fetch', async path => path === '/api/v1/auth/csrf'
    ? Response.json({ token: `token-${++tokens}`, headerName: 'X-CSRF-TOKEN' })
    : new Response(null, { status: 204 }))

  await request('/api/v1/auth/log-in', { method: 'POST', body: '{}' })
  await request('/api/v1/auth/log-out', { method: 'POST' })

  assert.equal(fetch.mock.callCount(), 4)
  assert.equal(fetch.mock.calls[1].arguments[1].headers.get('X-CSRF-TOKEN'), 'token-1')
  assert.equal(fetch.mock.calls[1].arguments[1].headers.get('Content-Type'), 'application/json')
  assert.equal(fetch.mock.calls[3].arguments[1].headers.get('X-CSRF-TOKEN'), 'token-2')
})

test('expired or revoked admin session notifies the shell without retrying the request', async t => {
  const events = new EventTarget()
  const received = []
  events.addEventListener('admin-session-changed', event => received.push(event.detail))
  globalThis.window = events
  t.after(() => { delete globalThis.window })
  let status = 401
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(
    { code: status === 401 ? 'AUTH_REQUIRED' : 'FORBIDDEN' },
    { status },
  ))
  await assert.rejects(request('/api/v1/admin/dashboard'), { status: 401 })
  status = 403
  await assert.rejects(request('/api/v1/admin/dashboard'), { status: 403 })
  assert.deepEqual(received, [401, 403])
  assert.equal(fetch.mock.callCount(), 2)
})

test('a discarded admin response cannot expire the current view', async t => {
  const controller = new AbortController()
  const events = new EventTarget()
  const received = []
  events.addEventListener('admin-session-changed', event => received.push(event.detail))
  globalThis.window = events
  t.after(() => { delete globalThis.window })
  t.mock.method(globalThis, 'fetch', async () => {
    controller.abort()
    return Response.json({ code: 'AUTH_REQUIRED' }, { status: 401 })
  })

  await assert.rejects(request('/api/v1/admin/dashboard', { signal: controller.signal }), { status: 401 })
  assert.deepEqual(received, [])
})
