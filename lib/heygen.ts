// Server-side HeyGen v3 client.
// The API key lives ONLY here, on the server (HEYGEN_API_KEY env var).
// It is never sent to the browser. Design: docs/AVATAR_ONBOARDING.md

const BASE = "https://api.heygen.com/v3";

export function heygenConfigured() {
  return Boolean(process.env.HEYGEN_API_KEY);
}

export async function heygen(path: string, init: RequestInit = {}) {
  const key = process.env.HEYGEN_API_KEY;
  if (!key) {
    return { ok: false, status: 503, data: { error: "heygen_not_configured" } };
  }
  const res = await fetch(BASE + path, {
    ...init,
    headers: {
      "X-Api-Key": key,
      "Content-Type": "application/json",
      ...(init.headers || {}),
    },
  });
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  return { ok: res.ok, status: res.status, data };
}

// Pull the plain-language reason out of a HeyGen error reply, so the page
// can show what HeyGen actually said instead of only our generic message.
// HeyGen's error shapes vary (error.message, error as a string, message,
// data.message), so check each one. The result is capped at 200 chars and
// never includes the API key (the key is only ever sent in a header).
export function heygenErrorReason(data: unknown, status: number): string {
  const raw = extractHeygenMessage(data);
  const lower = raw.toLowerCase();
  if (
    status === 402 ||
    lower.includes("insufficient_credit") ||
    lower.includes("insufficient credit") ||
    lower.includes("not enough credit") ||
    lower.includes("credit is insufficient")
  ) {
    return "HeyGen says: not enough credit in the API wallet (insufficient credit). Top up the wallet before creating an avatar.";
  }
  if (
    status === 401 ||
    status === 403 ||
    lower.includes("invalid api key") ||
    lower.includes("invalid api_key") ||
    lower.includes("unauthorized") ||
    lower.includes("authentication failed")
  ) {
    return "HeyGen says: the API key was rejected. Check HEYGEN_API_KEY in .env.local and restart the server.";
  }
  if (raw) return `HeyGen says: ${raw}`;
  return `HeyGen returned HTTP ${status} with no error message.`;
}

function extractHeygenMessage(data: unknown): string {
  if (typeof data === "string") return data.slice(0, 200);
  if (!data || typeof data !== "object") return "";
  const d = data as Record<string, unknown>;
  const candidates: unknown[] = [
    d.error,
    d.message,
    (d.data as Record<string, unknown> | undefined)?.message,
    (d.data as Record<string, unknown> | undefined)?.error,
    d.detail,
  ];
  for (const c of candidates) {
    if (typeof c === "string" && c.trim()) return c.trim().slice(0, 200);
    if (c && typeof c === "object") {
      const m = (c as Record<string, unknown>).message;
      if (typeof m === "string" && m.trim()) return m.trim().slice(0, 200);
    }
  }
  return "";
}

// One shared failure shape for every avatar-engine route: the generic
// message for the step, plus `reason` — HeyGen's own words — for the page.
export function heygenErrorResponse(message: string, status: number, data: unknown) {
  return Response.json(
    { error: "heygen_error", message, reason: heygenErrorReason(data, status), detail: data },
    { status }
  );
}

export function notConfiguredResponse() {
  return Response.json(
    {
      error: "heygen_not_configured",
      message:
        "The server is not connected to the avatar engine yet (no API key configured). Nothing was uploaded or created.",
    },
    { status: 503 }
  );
}
