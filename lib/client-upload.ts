// Browser-side direct upload, shared by every media kind:
// 1) our server asks the engine for a presigned upload,
// 2) the browser PUTs the file bytes straight to storage,
// 3) our server completes the upload.
// The file never passes through our web server.

export class EngineNotConfigured extends Error {
  constructor(message: string) {
    super(message);
    this.name = "EngineNotConfigured";
  }
}

export async function uploadToEngine(
  file: Blob,
  filename: string,
  onProgress?: (pct: number) => void
): Promise<string> {
  const contentType = file.type || "application/octet-stream";
  const s1 = await fetch("/api/avatar/upload-session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename, contentType, sizeBytes: file.size }),
  });
  const j1 = await s1.json().catch(() => ({}));
  if (!s1.ok) {
    if (j1.error === "heygen_not_configured") {
      throw new EngineNotConfigured(j1.message || "The avatar engine is not connected yet.");
    }
    throw new Error(j1.message || "Upload could not be started.");
  }
  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", j1.uploadUrl);
    const headers = (j1.uploadHeaders || {}) as Record<string, string>;
    Object.entries(headers).forEach(([k, v]) => xhr.setRequestHeader(k, v));
    if (!headers["Content-Type"] && !headers["content-type"]) {
      xhr.setRequestHeader("Content-Type", contentType);
    }
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () =>
      xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new Error("Upload failed."));
    xhr.onerror = () => reject(new Error("Upload failed (network)."));
    xhr.send(file);
  });
  const s3 = await fetch("/api/avatar/complete", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ assetId: j1.assetId }),
  });
  if (!s3.ok) throw new Error("The upload could not be completed.");
  return j1.assetId as string;
}
