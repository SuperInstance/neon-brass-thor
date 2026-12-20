// Same-origin read proxy to the Thor Plane Worker.
// The plane's public GET APIs send no CORS headers (verified 2026-12-19),
// so the shell fetches /api/* here and this function forwards server-side.
// GET only; ingest routes are never proxied (writes stay Thor -> Worker
// with the per-tenant secret, which never touches Pages).
const PLANE = 'https://thor-plane.casey-digennaro.workers.dev';

export async function onRequest(context) {
  const { request } = context;
  if (request.method !== 'GET') {
    return new Response(JSON.stringify({ ok: false, error: 'read-only proxy' }), {
      status: 405,
      headers: { 'content-type': 'application/json' },
    });
  }
  const url = new URL(request.url);
  const target = `${PLANE}${url.pathname}${url.search}`;
  const res = await fetch(target, { headers: { accept: 'application/json' } });
  const body = await res.arrayBuffer();
  return new Response(body, {
    status: res.status,
    headers: {
      'content-type': res.headers.get('content-type') ?? 'application/json',
      'cache-control': 'public, max-age=30',
    },
  });
}
