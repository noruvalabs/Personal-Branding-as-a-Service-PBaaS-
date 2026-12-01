import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Start the hosted consent flow for an avatar group.
// Returns HeyGen's consent page URL; the customer records there and is
// sent back to our site by the reroute_url. (Enterprise accounts can
// record consent in-site; normal accounts use this hosted page.)
export async function POST(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const { groupId } = await req.json().catch(() => ({}));
  if (!groupId) {
    return Response.json({ error: "missing_fields", message: "groupId is required." }, { status: 400 });
  }
  const origin = process.env.NEXT_PUBLIC_APP_URL || "http://localhost:3000";
  const { ok, status, data } = await heygen(`/avatars/${groupId}/consent`, {
    method: "POST",
    body: JSON.stringify({ reroute_url: `${origin}/avatar?step=status` }),
  });
  if (!ok) {
    return Response.json(
      { error: "heygen_error", message: "The avatar engine could not start the consent step.", detail: data },
      { status }
    );
  }
  const d = (data as { data?: Record<string, any> })?.data ?? (data as Record<string, any>);
  return Response.json({ consentUrl: d?.url ?? d?.consent_url });
}
