const _raw = (process.env.CONTROL_PLANE_URL || '').replace(/\/$/, '');
const _fallback = 'http://127.0.0.1:8000';

if (!_raw && process.env.NODE_ENV === 'production') {
  console.error('[ISRA] CONTROL_PLANE_URL is not set. Set it in Vercel project settings.');
}

export const CONTROL_PLANE_URL = _raw || _fallback;

export async function proxyControlPlane(path: string, token: string, init?: RequestInit) {
  const response = await fetch(`${CONTROL_PLANE_URL}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
    cache: 'no-store',
  });

  const text = await response.text();
  return new Response(text, {
    status: response.status,
    headers: {
      'Content-Type': response.headers.get('Content-Type') || 'application/json',
      'Cache-Control': 'no-store, no-cache',
    },
  });
}

export async function proxyControlPlaneStream(path: string, token: string, init?: RequestInit) {
  const response = await fetch(`${CONTROL_PLANE_URL}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      ...(init?.headers || {}),
    },
    cache: 'no-store',
  });

  return new Response(response.body, {
    status: response.status,
    headers: {
      'Content-Type': response.headers.get('Content-Type') || 'text/event-stream',
      'Cache-Control': response.headers.get('Cache-Control') || 'no-cache, no-transform',
      Connection: response.headers.get('Connection') || 'keep-alive',
      'X-Accel-Buffering': response.headers.get('X-Accel-Buffering') || 'no',
    },
  });
}
