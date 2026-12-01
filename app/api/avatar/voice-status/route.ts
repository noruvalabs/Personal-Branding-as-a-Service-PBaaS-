import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Poll an instant voice clone until it is ACTIVE or FAILED.
export async function GET(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const voiceId = new URL(req.url).searchParams.get("voiceId");
  if (!voiceId) {
    return Response.json({ error: "missing_fields", message: "voiceId is required." }, { status: 400 });
  }
  const { ok, status, data } = await heygen(`/models/audio/voices/${voiceId}`);
  if (!ok) {
    return Response.json(
      { error: "heygen_error", message: "Could not read the voice status.", detail: data },
      { status }
    );
  }
  const d = (data as { data?: Record<string, any> })?.data ?? (data as Record<string, any>);
  return Response.json({
    status: d?.status ?? "unknown",
    failureReason: d?.failure_reason ?? null,
  });
}
