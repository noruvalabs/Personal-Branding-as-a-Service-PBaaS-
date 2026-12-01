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
