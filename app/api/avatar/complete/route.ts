import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Step 3 of the direct upload: tell HeyGen the browser finished uploading.
export async function POST(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const { assetId } = await req.json().catch(() => ({}));
  if (!assetId) {
    return Response.json({ error: "missing_fields", message: "assetId is required." }, { status: 400 });
  }
  const { ok, status, data } = await heygen(`/assets/${assetId}/complete`, { method: "POST" });
  if (!ok) {
    return Response.json(
      { error: "heygen_error", message: "The avatar engine could not complete the upload.", detail: data },
      { status }
    );
  }
  return Response.json({ completed: true, assetId });
}
