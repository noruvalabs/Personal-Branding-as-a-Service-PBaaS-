import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Poll training status for the look, and consent status for the group.
export async function GET(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const url = new URL(req.url);
  const lookId = url.searchParams.get("lookId");
  const groupId = url.searchParams.get("groupId");
  if (!lookId) {
    return Response.json({ error: "missing_fields", message: "lookId is required." }, { status: 400 });
  }
  const look = await heygen(`/avatars/looks/${lookId}`);
  if (!look.ok) {
    return Response.json(
      { error: "heygen_error", message: "Could not read the training status.", detail: look.data },
      { status: look.status }
    );
  }
  const ld = (look.data as { data?: Record<string, any> })?.data ?? (look.data as Record<string, any>);
  let consentStatus: string | null = null;
  if (groupId) {
    const group = await heygen(`/avatars/${groupId}`);
    if (group.ok) {
      const gd = (group.data as { data?: Record<string, any> })?.data ?? (group.data as Record<string, any>);
      consentStatus = gd?.consent_status ?? null;
    }
  }
  return Response.json({
    trainingStatus: ld?.status ?? "unknown",
    error: ld?.error ?? null,
    consentStatus,
  });
}
