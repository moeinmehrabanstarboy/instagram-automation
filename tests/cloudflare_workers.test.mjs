import assert from 'node:assert/strict';
import { generateKeyPairSync, verify as verifySignature } from 'node:crypto';
import { afterEach, test } from 'node:test';
import dispatchWorker, { shouldDispatchAtLocalTime } from '../cloudflare/workers/daily-dispatch/src/index.js';
import adminWorker from '../cloudflare/workers/admin-dashboard/src/index.js';

const originalFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = originalFetch;
});

test('daily dispatcher health endpoint confirms runtime without exposing configuration', async () => {
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/healthz'),
    {},
  );
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store, private');
  assert.equal(response.headers.get('x-content-type-options'), 'nosniff');
  assert.equal(response.headers.get('x-robots-tag'), 'noindex, nofollow, noarchive');
  assert.deepEqual(await response.json(), { status: 'ok' });
});

test('daily dispatcher health endpoint is read-only and rejects other methods', async () => {
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/healthz', { method: 'POST' }),
    { MANUAL_TRIGGER_TOKEN: 'm'.repeat(48) },
  );
  assert.equal(response.status, 404);
});

test('daily dispatcher rejects unauthenticated manual requests', async () => {
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', { method: 'POST' }),
    { MANUAL_TRIGGER_TOKEN: 'a'.repeat(40) },
  );
  assert.equal(response.status, 401);
});

test('daily dispatcher rejects an invalid repository path', async () => {
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: { Authorization: `Bearer ${'m'.repeat(48)}` },
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_DISPATCH_TOKEN: 'github-test-token-with-sufficient-length',
      GITHUB_REPOSITORY: 'owner/repo?query=bad',
    },
  );
  assert.equal(response.status, 502);
});

test('daily dispatcher sends workflow_dispatch to main', async () => {
  let captured;
  globalThis.fetch = async (url, options) => {
    captured = { url: String(url), options };
    return new Response(null, { status: 204 });
  };
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: { Authorization: `Bearer ${'m'.repeat(48)}` },
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_DISPATCH_TOKEN: 'github-test-token-with-sufficient-length',
      GITHUB_REPOSITORY: 'owner/instagram-automation',
    },
  );
  assert.equal(response.status, 202);
  assert.match(captured.url, /actions\/workflows\/content-pipeline\.yml\/dispatches$/);
  assert.deepEqual(JSON.parse(captured.options.body).ref, 'main');
  assert.match(JSON.parse(captured.options.body).inputs.run_id, /^[0-9a-f-]{36}$/);
});

test('admin dashboard rejects missing and weak access tokens', async () => {
  const missing = await adminWorker.fetch(
    new Request('https://admin.example/api/overview'),
    { ADMIN_DASHBOARD_TOKEN: 'x'.repeat(10) },
  );
  assert.equal(missing.status, 401);
});

test('admin dashboard returns only operational aggregates and metadata', async () => {
  const secret = 'service-role-secret-that-must-not-leak';
  globalThis.fetch = async (url, options = {}) => {
    const requestUrl = String(url);
    if (options.method === 'HEAD') {
      return new Response(null, {
        status: 200,
        headers: { 'content-range': '0-0/7' },
      });
    }
    if (requestUrl.includes('/content_items?')) {
      assert.match(requestUrl, /content_type=eq\.educational/);
      return Response.json([{ id: 'content-1', title_fa: 'آموزش امنیت دیجیتال', status: 'published', safety_status: 'passed', created_at: '2026-12-05T00:00:00Z' }]);
    }
    if (requestUrl.includes('/automation_runs?')) {
      return Response.json([{ id: 'run-1', status: 'completed', current_stage: 'publishing', started_at: '2026-12-05T00:00:00Z' }]);
    }
    if (requestUrl.includes('/publishing_queue?')) {
      return Response.json([{ id: 'queue-1', status: 'published', attempts: 1, scheduled_at: '2026-12-05T00:00:00Z' }]);
    }
    if (requestUrl.includes('/automation_errors?')) {
      return Response.json([{ run_id: 'run-2', stage: 'generation', error_type: 'ProviderError', created_at: '2026-12-05T00:00:00Z' }]);
    }
    if (requestUrl.includes('/analytics?')) {
      return Response.json([
        { metric_name: 'reach', metric_value: 123, captured_at: '2026-12-05T00:00:00Z', external_media_id: 'media-1' },
        { metric_name: 'reach', metric_value: 456, captured_at: '2026-12-05T00:00:00Z', external_media_id: 'media-2' },
      ]);
    }
    if (requestUrl.includes('/usage_events?')) {
      return Response.json([{ service: 'gemini', metric: 'generation_requests', quantity: 1, unit: 'request' }]);
    }
    throw new Error(`Unexpected request: ${requestUrl}`);
  };
  const response = await adminWorker.fetch(
    new Request('https://admin.example/api/overview', {
      headers: { Authorization: `Bearer ${'a'.repeat(48)}` },
    }),
    {
      ADMIN_DASHBOARD_TOKEN: 'a'.repeat(48),
      SUPABASE_URL: 'https://project.supabase.co',
      SUPABASE_SERVICE_ROLE_KEY: secret,
    },
  );
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.counts.contents, 7);
  assert.equal(payload.counts.paused, 7);
  assert.equal(payload.recent_queue[0].status, 'published');
  assert.equal(payload.recent_contents[0].title_fa, 'آموزش امنیت دیجیتال');
  assert.equal(payload.analytics_summary.length, 2);
  assert.equal(payload.analytics_summary[0].metric_name, 'reach');
  assert.equal(payload.analytics_summary[0].media_id, 'media-1');
  assert.equal(payload.analytics_summary[1].media_id, 'media-2');
  assert.equal(payload.analytics_summary[1].latest_value, 456);
  assert.equal(payload.usage_summary[0].quantity, 1);
  assert.equal(JSON.stringify(payload).includes(secret), false);
});


test('dispatcher sends a privacy-safe notification when dispatch fails', async () => {
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    throw new Error('fetch should not be needed for invalid repository');
  };
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: { Authorization: `Bearer ${'m'.repeat(48)}` },
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_DISPATCH_TOKEN: 'github-test-token-with-sufficient-length',
      GITHUB_REPOSITORY: 'owner/repo?invalid',
      NOTIFICATION_WEBHOOK_URL: 'https://notify.example/hooks/abc',
    },
  );
  assert.equal(response.status, 502);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'https://notify.example/hooks/abc');
  assert.equal(calls[0].options.redirect, 'error');
  const body = JSON.parse(calls[0].options.body);
  assert.equal(body.event, 'scheduler_dispatch_failed');
  assert.equal('repository' in body, false);
  assert.equal(body.error_type, 'Error');
  assert.equal(JSON.stringify(body).includes('github-test-token-with-sufficient-length'), false);
});

test('dispatcher refuses insecure notification webhook URLs without making a request', async () => {
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    throw new Error('unexpected network request');
  };
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: { Authorization: `Bearer ${'m'.repeat(48)}` },
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_DISPATCH_TOKEN: 'github-test-token-with-sufficient-length',
      GITHUB_REPOSITORY: 'owner/repo?invalid',
      NOTIFICATION_WEBHOOK_URL: 'http://notify.example/hooks/abc',
    },
  );
  assert.equal(response.status, 502);
  assert.equal(calls, 0);
});

test('daily dispatcher creates a short-lived GitHub App installation token from an RSA PEM key', async () => {
  const { privateKey, publicKey } = generateKeyPairSync('rsa', {
    modulusLength: 2048,
    publicKeyEncoding: { type: 'spki', format: 'pem' },
    privateKeyEncoding: { type: 'pkcs1', format: 'pem' },
  });
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).includes('/app/installations/12345/access_tokens')) {
      return Response.json({ token: 'installation-token-that-is-long-enough' });
    }
    if (String(url).endsWith('/dispatches')) return new Response(null, { status: 204 });
    throw new Error(`Unexpected request: ${String(url)}`);
  };

  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: { Authorization: `Bearer ${'m'.repeat(48)}` },
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_APP_ID: '98765',
      GITHUB_INSTALLATION_ID: '12345',
      GITHUB_APP_PRIVATE_KEY: privateKey,
      GITHUB_REPOSITORY: 'owner/instagram-automation',
    },
  );
  assert.equal(response.status, 202);
  assert.equal(calls.length, 2);
  const jwt = calls[0].options.headers.Authorization.replace('Bearer ', '');
  const [headerPart, payloadPart, signaturePart] = jwt.split('.');
  const payload = JSON.parse(Buffer.from(payloadPart, 'base64url').toString('utf8'));
  assert.equal(payload.iss, '98765');
  assert.equal(payload.exp - payload.iat, 600);
  assert.equal(
    verifySignature(
      'RSA-SHA256',
      Buffer.from(`${headerPart}.${payloadPart}`),
      publicKey,
      Buffer.from(signaturePart, 'base64url'),
    ),
    true,
  );
  assert.equal(calls[1].options.headers.Authorization, 'Bearer installation-token-that-is-long-enough');
});


test('daily dispatcher accepts PKCS#8 private keys', async () => {
  const { privateKey } = generateKeyPairSync('rsa', {
    modulusLength: 2048,
    publicKeyEncoding: { type: 'spki', format: 'pem' },
    privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
  });
  const calls = [];
  let dispatchCalled = false;
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).includes('/app/installations/12345/access_tokens')) {
      return Response.json({ token: 'installation-token-that-is-long-enough' });
    }
    if (String(url).endsWith('/dispatches')) {
      dispatchCalled = true;
      return new Response(null, { status: 204 });
    }
    throw new Error(`Unexpected request: ${String(url)}`);
  };
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: { Authorization: `Bearer ${'m'.repeat(48)}` },
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_APP_ID: '98765',
      GITHUB_INSTALLATION_ID: '12345',
      GITHUB_APP_PRIVATE_KEY: privateKey,
      GITHUB_REPOSITORY: 'owner/instagram-automation',
    },
  );
  assert.equal(response.status, 202);
  assert.equal(dispatchCalled, true);
  assert.equal(calls.length, 2);
});

test('daily scheduler stays at 08:17 Europe/Berlin across daylight-saving changes', () => {
  assert.equal(shouldDispatchAtLocalTime(new Date('2026-01-15T07:17:00Z'), 'Europe/Berlin'), true);
  assert.equal(shouldDispatchAtLocalTime(new Date('2026-07-15T06:17:00Z'), 'Europe/Berlin'), true);
  assert.equal(shouldDispatchAtLocalTime(new Date('2026-07-15T07:17:00Z'), 'Europe/Berlin'), false);
});


test('scheduled dispatcher reports invalid timezone configuration without exposing values', async () => {
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    return new Response(null, { status: 204 });
  };
  const pending = [];
  dispatchWorker.scheduled({}, {
    TIMEZONE: "Invalid/Timezone",
    NOTIFICATION_WEBHOOK_URL: "https://notify.example/hooks/abc",
    GITHUB_REPOSITORY: "owner/repo",
  }, { waitUntil: (promise) => pending.push(promise) });
  await Promise.all(pending);
  assert.equal(calls.length, 1);
  const payload = JSON.parse(calls[0].options.body);
  assert.equal(payload.event, "scheduler_dispatch_failed");
  assert.equal(payload.error_type, "RangeError");
  assert.equal(JSON.stringify(payload).includes("Invalid/Timezone"), false);
});


test('admin dashboard health endpoint is public but reveals no configuration', async () => {
  const response = await adminWorker.fetch(
    new Request('https://admin.example/healthz'),
    {},
  );
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store, private');
  assert.equal(response.headers.get('x-content-type-options'), 'nosniff');
  assert.equal(response.headers.get('x-robots-tag'), 'noindex, nofollow, noarchive');
  assert.deepEqual(await response.json(), { status: 'ok' });
});

test('admin dashboard rejects unsafe Supabase base URLs before sending credentials', async () => {
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    throw new Error('must not send service credentials to an untrusted base URL');
  };
  const response = await adminWorker.fetch(
    new Request('https://admin.example/api/overview', {
      headers: { Authorization: `Bearer ${'a'.repeat(48)}` },
    }),
    {
      ADMIN_DASHBOARD_TOKEN: 'a'.repeat(48),
      SUPABASE_URL: 'http://attacker.example',
      SUPABASE_SERVICE_ROLE_KEY: 'service-role-secret',
    },
  );
  assert.equal(response.status, 502);
  assert.equal(calls, 0);
});

test('admin dashboard applies security headers to not-found responses', async () => {
  const response = await adminWorker.fetch(
    new Request('https://admin.example/not-found'),
    {},
  );
  assert.equal(response.status, 404);
  assert.equal(response.headers.get('x-frame-options'), 'DENY');
  assert.equal(response.headers.get('content-security-policy').includes("frame-ancestors 'none'"), true);
});


test('daily dispatcher rejects a manual request body before contacting GitHub', async () => {
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    throw new Error('network must not be used');
  };
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${'m'.repeat(48)}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ arbitrary: 'input' }),
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_DISPATCH_TOKEN: 'github-test-token-that-is-long-enough',
      GITHUB_REPOSITORY: 'owner/instagram-automation',
    },
  );
  assert.equal(response.status, 400);
  assert.equal(calls, 0);
});

test('daily dispatcher rejects weak fallback GitHub tokens', async () => {
  const response = await dispatchWorker.fetch(
    new Request('https://worker.example/dispatch', {
      method: 'POST',
      headers: { Authorization: `Bearer ${'m'.repeat(48)}` },
    }),
    {
      MANUAL_TRIGGER_TOKEN: 'm'.repeat(48),
      GITHUB_DISPATCH_TOKEN: 'short',
      GITHUB_REPOSITORY: 'owner/instagram-automation',
    },
  );
  assert.equal(response.status, 502);
  const payload = await response.json();
  assert.equal(payload.error_type, 'Error');
});
