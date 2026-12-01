import { heygen, heygenConfigured, notConfiguredResponse } from "@/lib/heygen";

// Step 1 of the direct upload: ask HeyGen for a presigned upload.
// The browser then PUTs the video bytes straight to storage (step 2,
// done in the browser) — the video never passes through our server.
export async function POST(req: Request) {
  if (!heygenConfigured()) return notConfiguredResponse();
  const { filename, contentType, sizeBytes } = await req.json().catch(() => ({}));
  if (!filename || !contentType || !sizeBytes) {
    return Response.json(
      { error: "missing_fields", message: "filename, contentType and sizeBytes are required." },
      { status: 400 }
    );
  }
  const { ok, status, data } = await heygen("/assets/direct-uploads", {
    method: "POST",
    body: JSON.stringify({
      filename,
      content_type: contentType,
      size_bytes: sizeBytes,
    }),
  });
  if (!ok) {
    return Response.json(
      { error: "heygen_error", message: "The avatar engine refused the upload request.", detail: data },
      { status }
    );
  }
  const d = (data as { data?: Record<string, unknown> })?.data ?? (data as Record<string, unknown>);
  return Response.json({
    assetId: d?.asset_id ?? d?.id,
    uploadUrl: d?.upload_url,
    uploadHeaders: d?.upload_headers ?? {},
  });
}
