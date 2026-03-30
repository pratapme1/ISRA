const RAW_CONTROL_PLANE_URL = (process.env.CONTROL_PLANE_URL || "").replace(/\/$/, "");
const LOCAL_CONTROL_PLANE_FALLBACK = "http://127.0.0.1:8000";
const PROXY_VERSION = "2026-03-30-control-proxy-v1";
const IS_PRODUCTION = process.env.VERCEL_ENV === "production" || process.env.NODE_ENV === "production";
const DEV_TOKENS = new Set([
  "dev-viewer-token",
  "dev-operator-token",
  "dev-control-plane-token",
]);

type ControlPlaneRole = "viewer" | "operator";

function sliceCommitSha(value: string | undefined) {
  if (!value) return "unknown";
  return value.slice(0, 12);
}

function debugHeaders(overrides?: HeadersInit) {
  const headers = new Headers(overrides);
  headers.set("Cache-Control", "no-store, no-cache, max-age=0, must-revalidate");
  headers.set("Pragma", "no-cache");
  headers.set("X-ISRA-Route-Version", PROXY_VERSION);
  headers.set("X-ISRA-Deployment-Env", process.env.VERCEL_ENV || process.env.NODE_ENV || "unknown");
  headers.set("X-ISRA-Commit-Sha", sliceCommitSha(process.env.VERCEL_GIT_COMMIT_SHA));
  headers.set("X-ISRA-Control-Plane-Host", RAW_CONTROL_PLANE_URL ? new URL(RAW_CONTROL_PLANE_URL).host : "localhost-fallback");
  return headers;
}

export function controlPlaneErrorResponse(status: number, message: string, details?: Record<string, string>) {
  return new Response(
    JSON.stringify({
      error: message,
      ...(details ? { details } : {}),
    }),
    {
      status,
      headers: debugHeaders({ "Content-Type": "application/json" }),
    },
  );
}

function resolveControlPlaneUrl() {
  if (RAW_CONTROL_PLANE_URL) return RAW_CONTROL_PLANE_URL;
  if (IS_PRODUCTION) {
    throw new Error("CONTROL_PLANE_URL is not set in production.");
  }
  return LOCAL_CONTROL_PLANE_FALLBACK;
}

function ensureToken(token: string | undefined, role: ControlPlaneRole) {
  if (token && (!IS_PRODUCTION || !DEV_TOKENS.has(token))) return token;

  if (!IS_PRODUCTION) {
    return role === "viewer" ? "dev-viewer-token" : "dev-operator-token";
  }

  if (!token) {
    throw new Error(`Missing CONTROL_PLANE_${role.toUpperCase()} token in production.`);
  }

  throw new Error(`Refusing to use a development ${role} token in production.`);
}

export function getViewerTokenOrThrow() {
  return ensureToken(
    process.env.CONTROL_PLANE_VIEWER_TOKEN ||
      process.env.CONTROL_PLANE_ADMIN_TOKEN ||
      process.env.CONTROL_PLANE_API_TOKEN,
    "viewer",
  );
}

export function getOperatorTokenOrThrow() {
  return ensureToken(
    process.env.CONTROL_PLANE_OPERATOR_TOKEN ||
      process.env.CONTROL_PLANE_ADMIN_TOKEN ||
      process.env.CONTROL_PLANE_API_TOKEN,
    "operator",
  );
}

export async function proxyControlPlane(path: string, token: string, init?: RequestInit) {
  let controlPlaneUrl: string;
  try {
    controlPlaneUrl = resolveControlPlaneUrl();
  } catch (error) {
    return controlPlaneErrorResponse(503, error instanceof Error ? error.message : "Control plane URL is not configured.");
  }

  let response: Response;
  try {
    response = await fetch(`${controlPlaneUrl}${path}`, {
      ...init,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
      cache: "no-store",
    });
  } catch (error) {
    return controlPlaneErrorResponse(502, "Failed to reach the control plane.", {
      reason: error instanceof Error ? error.message : "unknown_error",
    });
  }

  const text = await response.text();
  const headers = debugHeaders({
    "Content-Type": response.headers.get("Content-Type") || "application/json",
  });
  headers.set("X-ISRA-Upstream-Status", String(response.status));

  return new Response(text, {
    status: response.status,
    headers,
  });
}

export async function proxyControlPlaneStream(path: string, token: string, init?: RequestInit) {
  let controlPlaneUrl: string;
  try {
    controlPlaneUrl = resolveControlPlaneUrl();
  } catch (error) {
    return controlPlaneErrorResponse(503, error instanceof Error ? error.message : "Control plane URL is not configured.");
  }

  let response: Response;
  try {
    response = await fetch(`${controlPlaneUrl}${path}`, {
      ...init,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(init?.headers || {}),
      },
      cache: "no-store",
    });
  } catch (error) {
    return controlPlaneErrorResponse(502, "Failed to reach the control plane.", {
      reason: error instanceof Error ? error.message : "unknown_error",
    });
  }

  const headers = debugHeaders({
    "Content-Type": response.headers.get("Content-Type") || "text/event-stream",
    "Cache-Control": response.headers.get("Cache-Control") || "no-cache, no-transform",
    Connection: response.headers.get("Connection") || "keep-alive",
    "X-Accel-Buffering": response.headers.get("X-Accel-Buffering") || "no",
  });
  headers.set("X-ISRA-Upstream-Status", String(response.status));

  return new Response(response.body, {
    status: response.status,
    headers,
  });
}
