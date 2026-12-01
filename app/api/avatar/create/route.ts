import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Create the digital twin from the uploaded footage.
// The voice clone is automatic: the reply carries default_voice_id.
export async function POST(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const { assetId, name } = await req.json().catch(() => ({}));
  if (!assetId || !name) {
    return Response.json(
      { error: "missing_fields", message: "assetId and name are required." },
      { status: 400 }
    );
  }
  const { ok, status, data } = await heygen("/avatars", {
    method: "POST",
    body: JSON.stringify({
      type: "digital_twin",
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
