// Client-side checks for uploaded media, run in the browser before upload.
// The rules come from the avatar engine's own requirements
// (docs/AVATAR_ONBOARDING.md + HeyGen v3 docs):
//  - Twin video: 15 s to 10 min, one person facing the camera, voice audible.
//  - Photo avatar: JPEG/PNG, at least 512x512, one clear front-facing face.
//  - Instant voice clone: MP3 or WAV, about 1 minute of clear speech
//    (only the first 3 minutes are used), up to 100 MB.
// Every failed check tells the user exactly what to fix and asks for a
// re-upload. Checks a browser cannot do (e.g. face detection where the
// FaceDetector API is missing) are reported as "skip" — never faked as pass;
// the engine verifies those itself when the avatar is created.

export type CheckStatus = "pass" | "fail" | "warn" | "skip";
export type Check = { label: string; status: CheckStatus; message: string };
export type Validation = {
  ok: boolean; // true when nothing failed (warnings are allowed)
  checks: Check[];
  durationSec?: number;
  width?: number;
  height?: number;
};

const MB = 1024 * 1024;

function loadElement<T extends HTMLVideoElement | HTMLAudioElement>(
  tag: "video" | "audio",
  url: string
): Promise<T> {
  return new Promise((resolve, reject) => {
    const el = document.createElement(tag) as T;
    el.preload = "metadata";
    el.muted = true;
    el.src = url;
    el.onloadedmetadata = () => resolve(el);
    el.onerror = () => reject(new Error("unreadable"));
  });
}

// Average brightness (0-255) of whatever is currently drawn in the video,
// or null when sampling is not possible.
function frameBrightness(video: HTMLVideoElement): number | null {
  try {
    const canvas = document.createElement("canvas");
    canvas.width = 64;
    canvas.height = 64;
    const ctx = canvas.getContext("2d");
    if (!ctx || !video.videoWidth) return null;
    ctx.drawImage(video, 0, 0, 64, 64);
    const data = ctx.getImageData(0, 0, 64, 64).data;
    let sum = 0;
    for (let i = 0; i < data.length; i += 4) {
      sum += 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
    }
    return sum / (data.length / 4);
  } catch {
    return null;
  }
}

function seekTo(video: HTMLVideoElement, t: number): Promise<void> {
  return new Promise((resolve) => {
    const done = () => resolve();
    video.addEventListener("seeked", done, { once: true });
    setTimeout(done, 1200);
    try {
      video.currentTime = t;
    } catch {
      resolve();
    }
  });
}

// Face count via the browser's FaceDetector where it exists (Chrome/Edge).
// Returns null when the browser cannot do this check at all.
async function countFaces(source: HTMLVideoElement | HTMLImageElement): Promise<number | null> {
  try {
    const FD = (window as unknown as { FaceDetector?: new () => { detect: (s: unknown) => Promise<unknown[]> } }).FaceDetector;
    if (!FD) return null;
    const detector = new FD();
    const faces = await detector.detect(source as never);
    return faces.length;
  } catch {
    return null;
  }
}

function faceCheck(count: number | null): Check {
  if (count === null) {
    return {
      label: "Face",
      status: "skip",
      message: "This browser cannot check faces — the engine will verify your face when the avatar is created.",
    };
  }
  if (count === 0) {
    return { label: "Face", status: "fail", message: "No face was found. Please upload a file where your face is clearly visible, facing the camera." };
  }
  if (count > 1) {
    return { label: "Face", status: "fail", message: "More than one person was found. The file must show only you." };
  }
  return { label: "Face", status: "pass", message: "One face found, facing the camera." };
}

function brightnessCheck(value: number | null, what: string): Check {
  if (value === null) {
    return { label: "Lighting", status: "skip", message: "Lighting could not be measured in this browser." };
  }
  if (value < 35) {
    return { label: "Lighting", status: "fail", message: `The ${what} looks too dark. Please re-upload one taken with more light on your face.` };
  }
  if (value > 245) {
    return { label: "Lighting", status: "warn", message: `The ${what} looks very bright — a softer light usually gives a better avatar.` };
  }
  return { label: "Lighting", status: "pass", message: "Lighting looks fine." };
}

export async function validateVideoFile(file: File): Promise<Validation> {
  const checks: Check[] = [];
  const url = URL.createObjectURL(file);
  try {
    const typeOk =
      ["video/mp4", "video/webm", "video/quicktime"].includes(file.type) ||
      /\.(mp4|webm|mov)$/i.test(file.name);
    checks.push(
      typeOk
        ? { label: "Format", status: "pass", message: "MP4, WebM or MOV video." }
        : { label: "Format", status: "fail", message: "This file is not a supported video. Please upload an MP4, WebM or MOV video." }
    );
    checks.push(
      file.size <= 200 * MB
        ? { label: "File size", status: "pass", message: `${(file.size / MB).toFixed(1)} MB (limit 200 MB).` }
        : { label: "File size", status: "fail", message: "The video is larger than 200 MB. Please upload a shorter or smaller file." }
    );
    if (!typeOk) return { ok: false, checks };

    const video = await loadElement<HTMLVideoElement>("video", url);
    const duration = video.duration;
    const width = video.videoWidth;
    const height = video.videoHeight;

    if (!isFinite(duration) || duration === 0) {
      checks.push({ label: "Length", status: "fail", message: "The video length could not be read. The file may be damaged — please upload a different copy." });
    } else if (duration < 15) {
      checks.push({ label: "Length", status: "fail", message: `The video is only ${Math.round(duration)} seconds. The engine needs at least 15 seconds — about 2 minutes works best. Please upload a longer video.` });
    } else if (duration > 600) {
      checks.push({ label: "Length", status: "fail", message: "The video is longer than 10 minutes. Please upload a shorter clip (about 2 minutes is ideal)." });
    } else if (duration < 60) {
      checks.push({ label: "Length", status: "warn", message: `${Math.round(duration)} seconds — this works, but about 2 minutes gives a better avatar and voice.` });
    } else {
      checks.push({ label: "Length", status: "pass", message: `${Math.round(duration)} seconds — good length.` });
    }

    if (!width || !height) {
      checks.push({ label: "Picture quality", status: "fail", message: "The video picture could not be read. Please upload a different copy." });
    } else if (Math.max(width, height) < 480 || Math.min(width, height) < 270) {
      // Orientation-aware: a portrait phone video (e.g. 478x850) is
      // fine — judge by long/short side, not width/height.
      checks.push({ label: "Picture quality", status: "fail", message: `The picture is ${width}x${height}, which is too small for an avatar. Please upload at least 480x270 (HD is best).` });
    } else if (Math.max(width, height) < 1280 || Math.min(width, height) < 720) {
      checks.push({ label: "Picture quality", status: "warn", message: `${width}x${height} — usable, but HD (1280x720 or more) gives a sharper avatar.` });
    } else {
      checks.push({ label: "Picture quality", status: "pass", message: `${width}x${height} — good quality.` });
    }

    const anyVideo = video as HTMLVideoElement & {
      audioTracks?: { length: number };
      mozHasAudio?: boolean;
      webkitAudioDecodedByteRate?: number;
    };
    let hasAudio: boolean | null = null;
    if (anyVideo.audioTracks) hasAudio = anyVideo.audioTracks.length > 0;
    else if (typeof anyVideo.mozHasAudio === "boolean") hasAudio = anyVideo.mozHasAudio;
    else if (typeof anyVideo.webkitAudioDecodedByteRate === "number") hasAudio = anyVideo.webkitAudioDecodedByteRate > 0;
    checks.push(
      hasAudio === false
        ? { label: "Sound", status: "fail", message: "No sound was found in this video. Your voice clone is made from this video, so please upload one where you are talking." }
        : hasAudio === true
          ? { label: "Sound", status: "pass", message: "Sound found — your voice can be cloned from this video." }
          : { label: "Sound", status: "skip", message: "Sound could not be checked in this browser — make sure you are talking in the video." }
    );

    // Lighting + face from a middle frame.
    if (isFinite(duration) && duration > 0) await seekTo(video, Math.min(duration / 2, duration - 0.2));
    checks.push(brightnessCheck(frameBrightness(video), "video"));
    checks.push(faceCheck(await countFaces(video)));

    return { ok: !checks.some((c) => c.status === "fail"), checks, durationSec: duration, width, height };
  } catch {
    checks.push({ label: "File", status: "fail", message: "This file could not be read as a video. Please upload a different copy." });
    return { ok: false, checks };
  } finally {
    URL.revokeObjectURL(url);
  }
}

export async function validatePhotoFile(file: File): Promise<Validation> {
  const checks: Check[] = [];
  const url = URL.createObjectURL(file);
  try {
    const typeOk =
      ["image/jpeg", "image/png", "image/webp"].includes(file.type) ||
      /\.(jpe?g|png|webp)$/i.test(file.name);
    checks.push(
      typeOk
        ? { label: "Format", status: "pass", message: "JPEG, PNG or WebP photo." }
        : { label: "Format", status: "fail", message: "This file is not a supported photo. Please upload a JPEG, PNG or WebP image." }
    );
    checks.push(
      file.size <= 20 * MB
        ? { label: "File size", status: "pass", message: `${(file.size / MB).toFixed(1)} MB (limit 20 MB).` }
        : { label: "File size", status: "fail", message: "The photo is larger than 20 MB. Please upload a smaller copy." }
    );
    if (!typeOk) return { ok: false, checks };

    const img = new Image();
    await new Promise<void>((resolve, reject) => {
      img.onload = () => resolve();
      img.onerror = () => reject(new Error("unreadable"));
      img.src = url;
    });
    const width = img.naturalWidth;
    const height = img.naturalHeight;
    if (!width || !height || Math.min(width, height) < 512) {
      checks.push({ label: "Picture quality", status: "fail", message: `The photo is ${width}x${height}. The engine needs at least 512x512 — please upload a larger, clearer photo.` });
    } else if (Math.min(width, height) < 1024) {
      checks.push({ label: "Picture quality", status: "warn", message: `${width}x${height} — usable, but a bigger photo gives a sharper avatar.` });
    } else {
      checks.push({ label: "Picture quality", status: "pass", message: `${width}x${height} — good quality.` });
    }

    // Lighting from the image itself.
    let lum: number | null = null;
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 64;
      canvas.height = 64;
      const ctx = canvas.getContext("2d");
      if (ctx) {
        ctx.drawImage(img, 0, 0, 64, 64);
        const data = ctx.getImageData(0, 0, 64, 64).data;
        let sum = 0;
        for (let i = 0; i < data.length; i += 4) sum += 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
        lum = sum / (data.length / 4);
      }
    } catch { /* keep null */ }
    checks.push(brightnessCheck(lum, "photo"));
    checks.push(faceCheck(await countFaces(img)));

    return { ok: !checks.some((c) => c.status === "fail"), checks, width, height };
  } catch {
    checks.push({ label: "File", status: "fail", message: "This file could not be read as a photo. Please upload a different copy." });
    return { ok: false, checks };
  } finally {
    URL.revokeObjectURL(url);
  }
}

export async function validateAudioFile(file: File): Promise<Validation> {
  const checks: Check[] = [];
  const url = URL.createObjectURL(file);
  try {
    const typeOk =
      ["audio/mpeg", "audio/wav", "audio/x-wav", "audio/wave"].includes(file.type) ||
      /\.(mp3|wav)$/i.test(file.name);
    checks.push(
      typeOk
        ? { label: "Format", status: "pass", message: "MP3 or WAV audio — what the voice engine accepts." }
        : { label: "Format", status: "fail", message: "The voice engine accepts MP3 or WAV only. Please convert this recording to MP3 or WAV and upload again." }
    );
    checks.push(
      file.size <= 100 * MB
        ? { label: "File size", status: "pass", message: `${(file.size / MB).toFixed(1)} MB (limit 100 MB).` }
        : { label: "File size", status: "fail", message: "The recording is larger than 100 MB. Please upload a shorter one." }
    );
    if (!typeOk) return { ok: false, checks };

    const audio = await loadElement<HTMLAudioElement>("audio", url);
    const duration = audio.duration;
    if (!isFinite(duration) || duration === 0) {
      checks.push({ label: "Length", status: "fail", message: "The recording length could not be read. The file may be damaged — please upload a different copy." });
    } else if (duration < 30) {
      checks.push({ label: "Length", status: "fail", message: `The recording is only ${Math.round(duration)} seconds. A voice clone needs at least 30 seconds of clear speech — about 1 minute is best. Please upload a longer recording.` });
    } else if (duration > 180) {
      checks.push({ label: "Length", status: "warn", message: `${Math.round(duration)} seconds — only the first 3 minutes are used for the clone.` });
    } else {
      checks.push({ label: "Length", status: "pass", message: `${Math.round(duration)} seconds — good length for a voice clone.` });
    }

    // Loudness: near-silence cannot make a voice; clipping sounds distorted.
    try {
      const buf = await file.arrayBuffer();
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AC();
      const decoded = await ctx.decodeAudioData(buf);
      const data = decoded.getChannelData(0);
      let sumSq = 0;
      let peak = 0;
      const step = Math.max(1, Math.floor(data.length / 200000));
      let n = 0;
      for (let i = 0; i < data.length; i += step) {
        sumSq += data[i] * data[i];
        peak = Math.max(peak, Math.abs(data[i]));
        n++;
      }
      const rms = Math.sqrt(sumSq / Math.max(n, 1));
      if (rms < 0.002) {
        checks.push({ label: "Sound", status: "fail", message: "This recording is almost silent. Please upload one where your voice is clear and easy to hear." });
      } else if (peak > 0.99) {
        checks.push({ label: "Sound", status: "warn", message: "The recording is very loud in places and may sound distorted. A normal speaking volume works best." });
      } else {
        checks.push({ label: "Sound", status: "pass", message: "Your voice is clear enough to clone." });
      }
      await ctx.close().catch(() => undefined);
    } catch {
      checks.push({ label: "Sound", status: "skip", message: "The sound could not be measured in this browser — make sure your voice is clear in the recording." });
    }

    return { ok: !checks.some((c) => c.status === "fail"), checks, durationSec: duration };
  } catch {
    checks.push({ label: "File", status: "fail", message: "This file could not be read as audio. Please upload a different copy." });
    return { ok: false, checks };
  } finally {
    URL.revokeObjectURL(url);
  }
}
