import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Instant voice clone from an uploaded audio asset
// (POST /v3/models/audio/voices with mode "instant").
// Returns 202 from the engine; poll /api/avatar/voice-status for ACTIVE.
export async function POST(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const { assetId, name } = await req.json().catch(() => ({}));
  if (!assetId || !name) {
    return Response.json(
      { error: "missing_fields", message: "assetId and name are required." },
      { status: 400 }
    );
  }
  const { ok, status, data } = await heygen("/models/audio/voices", {
    method: "POST",
    body: JSON.stringify({
      mode: "instant",
      name,
      audio: { type: "asset_id", asset_id: assetId },
      remove_background_noise: true,
    }),
  });
  if (!ok) {
    return Response.json(
      { error: "heygen_error", message: "The voice engine could not start cloning your voice.", detail: data },
      { status }
    );
  }
  const d = (data as { data?: Record<string, any> })?.data ?? (data as Record<string, any>);
  return Response.json({
    voiceId: d?.voice_id ?? d?.id,
    status: d?.status ?? "PENDING",
  });
}
