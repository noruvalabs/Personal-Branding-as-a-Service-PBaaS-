import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Create an avatar from the uploaded file:
//  kind "twin"  -> digital twin from video footage; the voice clone is
//                  automatic (the reply carries default_voice_id) and a
//                  consent step follows.
//  kind "photo" -> photo avatar from one still image; no consent step in
//                  the engine (permission is confirmed on our own page
//                  before upload), and the voice comes from the separate
//                  instant voice clone (see /api/avatar/voice-clone).
export async function POST(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const { assetId, name, kind } = await req.json().catch(() => ({}));
  if (!assetId || !name) {
    return Response.json(
      { error: "missing_fields", message: "assetId and name are required." },
      { status: 400 }
    );
  }
  const { ok, status, data } = await heygen("/avatars", {
    method: "POST",
    body: JSON.stringify({
      type: kind === "photo" ? "photo" : "digital_twin",
      name,
      file: { type: "asset_id", asset_id: assetId },
    }),
  });
  if (!ok) {
    return Response.json(
      { error: "heygen_error", message: "The avatar engine could not start creating your avatar.", detail: data },
      { status }
    );
  }
  const d = (data as { data?: Record<string, any> })?.data ?? (data as Record<string, any>);
  const item = d?.avatar_item ?? d;
  const group = d?.avatar_group ?? {};
  return Response.json({
    avatarId: item?.id,
    groupId: group?.id ?? item?.group_id,
    voiceId: item?.default_voice_id,
    status: item?.status ?? "processing",
  });
}
