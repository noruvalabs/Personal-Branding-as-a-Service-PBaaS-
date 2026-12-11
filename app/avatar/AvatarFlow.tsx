"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  validateAudioFile,
  validatePhotoFile,
  validateVideoFile,
  type Validation,
} from "@/lib/validate-media";
import { EngineNotConfigured, engineErrorMessage, uploadToEngine } from "@/lib/client-upload";
import {
  IconAlert,
  IconCheck,
  IconCheckCircle,
  IconImage,
  IconMic,
  IconMinusCircle,
  IconUpload,
  IconVideo,
  IconXCircle,
} from "../components/icons";

type Step = "intro" | "capture" | "review" | "consent" | "voice" | "status";
type Method = "record" | "video" | "photo";
type AvatarIds = {
  kind: "twin" | "photo";
  avatarId: string;
  groupId: string;
  voiceId?: string;
  assetId: string;
};

const SAMPLE_SCRIPT = `Hello, my name is [your name], and I help [your audience] with [your topic].
In this video I am creating my AI avatar, so I can share helpful videos every week
without sitting in front of a camera every time.
I will talk about the lessons I learn in my work, simple ideas my audience can use
right away, and stories from real projects.
Thank you for watching — this is my voice, my face, and my message.`;

function fmt(sec: number) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function DropBox(props: {
  icon: React.ReactNode;
  title: string;
  hint: string;
  accept: string;
  fileName?: string;
  boxKey: string;
  drag: string | null;
  setDrag: (k: string | null) => void;
  onFile: (f: File | null) => void;
}) {
  const active = props.drag === props.boxKey;
  return (
    <label
      className={`upload-box${active ? " dragging" : ""}`}
      onDragOver={(e) => { e.preventDefault(); props.setDrag(props.boxKey); }}
      onDragLeave={() => props.setDrag(null)}
      onDrop={(e) => {
        e.preventDefault();
        props.setDrag(null);
        props.onFile(e.dataTransfer.files?.[0] ?? null);
      }}
    >
      <input type="file" accept={props.accept} onChange={(e) => props.onFile(e.target.files?.[0] ?? null)} />
      <span className="up-icon">{props.icon}</span>
      <span className="up-title">{props.fileName ?? props.title}</span>
      <span className="up-hint">{props.fileName ? "Tap or drop to replace it" : props.hint}</span>
    </label>
  );
}

const CHECK_ICONS = {
  pass: IconCheckCircle,
  fail: IconXCircle,
  warn: IconAlert,
  skip: IconMinusCircle,
} as const;

function CheckList({ v }: { v: Validation }) {
  return (
    <ul className="checks">
      {v.checks.map((c, i) => {
        const Icon = CHECK_ICONS[c.status];
        return (
          <li key={i} className={`check-${c.status}`}>
            <span className="check-ic"><Icon size={13} /></span>
            <span><strong>{c.label}:</strong> {c.message}</span>
          </li>
        );
      })}
    </ul>
  );
}

export default function AvatarFlow() {
  const [step, setStep] = useState<Step>("intro");
  const [method, setMethod] = useState<Method>("record");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [blocked, setBlocked] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploadPct, setUploadPct] = useState<number | null>(null);

  // Camera recording state.
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);

  // Upload state.
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [videoVal, setVideoVal] = useState<Validation | null>(null);
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [photoVal, setPhotoVal] = useState<Validation | null>(null);
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [audioVal, setAudioVal] = useState<Validation | null>(null);
  const [checking, setChecking] = useState<string | null>(null);
  const [drag, setDrag] = useState<string | null>(null);
  const [permission, setPermission] = useState(false);

  const [ids, setIds] = useState<AvatarIds | null>(null);
  const [consentUrl, setConsentUrl] = useState<string | null>(null);
  const [training, setTraining] = useState<string>("processing");
  const [consentStatus, setConsentStatus] = useState<string | null>(null);
  const [trainError, setTrainError] = useState<string | null>(null);
  const [voiceState, setVoiceState] = useState<"idle" | "working" | "failed">("idle");
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const liveRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Resume: if this browser already created an avatar, offer the status step.
  // Returning from HeyGen's hosted consent page lands on ?step=status.
  useEffect(() => {
    try {
      const saved = localStorage.getItem("pbaas_avatar_ids");
      if (saved) {
        setIds(JSON.parse(saved));
        if (new URLSearchParams(window.location.search).get("step") === "status") {
          setStep("status");
        }
      }
    } catch { /* ignore */ }
  }, []);

  const stopCamera = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  }, []);

  async function openCamera() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" },
        audio: true,
      });
      streamRef.current = stream;
      if (liveRef.current) liveRef.current.srcObject = stream;
    } catch {
      setError("We could not open your camera. Please allow camera and microphone access in your browser, then try again.");
    }
  }

  useEffect(() => {
    if (step === "capture" && method === "record") openCamera();
    return () => { if (step !== "capture") stopCamera(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, method]);

  function startRecording() {
    if (!streamRef.current) return;
    chunksRef.current = [];
    const mime = MediaRecorder.isTypeSupported("video/webm") ? "video/webm" : "";
    const rec = new MediaRecorder(streamRef.current, mime ? { mimeType: mime } : undefined);
    rec.ondataavailable = (e) => { if (e.data.size) chunksRef.current.push(e.data); };
    rec.onstop = () => {
      const b = new Blob(chunksRef.current, { type: rec.mimeType || "video/webm" });
      setBlob(b);
      setBlobUrl(URL.createObjectURL(b));
      setStep("review");
    };
    recorderRef.current = rec;
    rec.start(1000);
    setRecording(true);
    setSeconds(0);
    timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000);
  }

  function stopRecording() {
    if (timerRef.current) clearInterval(timerRef.current);
    setRecording(false);
    recorderRef.current?.stop();
    stopCamera();
  }

  useEffect(() => {
    if (recording && seconds >= 150) stopRecording();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seconds, recording]);

  // ---- File picking + validation ----
  async function pickVideo(f: File | null) {
    setVideoFile(f);
    setVideoVal(null);
    if (videoUrl) URL.revokeObjectURL(videoUrl);
    setVideoUrl(f ? URL.createObjectURL(f) : null);
    if (!f) return;
    setChecking("video");
    setVideoVal(await validateVideoFile(f));
    setChecking(null);
  }

  async function pickPhoto(f: File | null) {
    setPhotoFile(f);
    setPhotoVal(null);
    if (photoUrl) URL.revokeObjectURL(photoUrl);
    setPhotoUrl(f ? URL.createObjectURL(f) : null);
    if (!f) return;
    setChecking("photo");
    setPhotoVal(await validatePhotoFile(f));
    setChecking(null);
  }

  async function pickAudio(f: File | null) {
    setAudioFile(f);
    setAudioVal(null);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioUrl(f ? URL.createObjectURL(f) : null);
    if (!f) return;
    setChecking("audio");
    setAudioVal(await validateAudioFile(f));
    setChecking(null);
  }

  // ---- Creation ----
  async function createFromSource(source: Blob, filename: string, kind: "twin" | "photo") {
    setBusy(true);
    setError(null);
    setBlocked(null);
    setUploadPct(null);
    try {
      const assetId = await uploadToEngine(source, filename, setUploadPct);
      const res = await fetch("/api/avatar/create", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assetId, name: name.trim() || "PBaaS customer", kind }),
      });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (j.error === "heygen_not_configured") {
          setBlocked(j.message || "The avatar engine is not connected yet.");
          return;
        }
        throw new Error(engineErrorMessage(j, "Avatar creation could not be started."));
      }
      const newIds: AvatarIds = {
        kind,
        avatarId: j.avatarId,
        groupId: j.groupId,
        voiceId: j.voiceId,
        assetId,
      };
      setIds(newIds);
      try { localStorage.setItem("pbaas_avatar_ids", JSON.stringify(newIds)); } catch { /* ignore */ }
      setStep(kind === "photo" ? "voice" : "consent");
    } catch (e) {
      if (e instanceof EngineNotConfigured) setBlocked(e.message);
      else setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
      setUploadPct(null);
    }
  }

  function createAvatar() {
    if (method === "record" && blob) {
      const ext = (blob.type || "").includes("mp4") ? "mp4" : "webm";
      void createFromSource(blob, `avatar-recording-${Date.now()}.${ext}`, "twin");
    } else if (method === "video" && videoFile) {
      void createFromSource(videoFile, videoFile.name, "twin");
    } else if (method === "photo" && photoFile) {
      if (ids?.kind === "photo") {
        // Avatar already created; only the voice clone is missing.
        setStep("voice");
        return;
      }
      void createFromSource(photoFile, photoFile.name, "photo");
    }
  }

  // ---- Instant voice clone (photo path) ----
  async function runVoiceClone() {
    if (!audioFile || !ids) return;
    setVoiceState("working");
    setVoiceError(null);
    setUploadPct(null);
    try {
      const assetId = await uploadToEngine(audioFile, audioFile.name, setUploadPct);
      const res = await fetch("/api/avatar/voice-clone", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assetId, name: `${name.trim() || "PBaaS customer"} voice` }),
      });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (j.error === "heygen_not_configured") {
          setBlocked(j.message || "The avatar engine is not connected yet.");
          setVoiceState("idle");
          return;
        }
        throw new Error(engineErrorMessage(j, "Voice cloning could not be started."));
      }
      const voiceId = j.voiceId as string;
      // Poll until ACTIVE or FAILED (usually seconds for an instant clone).
      for (let i = 0; i < 36; i++) {
        await new Promise((r) => setTimeout(r, 5000));
        const s = await fetch(`/api/avatar/voice-status?voiceId=${encodeURIComponent(voiceId)}`);
        const sj = await s.json().catch(() => ({}));
        if (sj.status === "ACTIVE") {
          const newIds = { ...ids, voiceId };
          setIds(newIds);
          try { localStorage.setItem("pbaas_avatar_ids", JSON.stringify(newIds)); } catch { /* ignore */ }
          setVoiceState("idle");
          setStep("status");
          return;
        }
        if (sj.status === "FAILED") {
          setVoiceState("failed");
          setVoiceError(
            sj.failureReason
              ? `The engine could not use this recording (${sj.failureReason}). Please upload a clearer one — about 1 minute of you talking in a quiet room.`
              : "The engine could not use this recording. Please upload a clearer one — about 1 minute of you talking in a quiet room."
          );
          return;
        }
      }
      setVoiceState("failed");
      setVoiceError("The voice is taking too long to prepare. Please try again in a few minutes.");
    } catch (e) {
      if (e instanceof EngineNotConfigured) setBlocked(e.message);
      else setVoiceError(e instanceof Error ? e.message : "Something went wrong.");
      setVoiceState("failed");
    } finally {
      setUploadPct(null);
    }
  }

  useEffect(() => {
    if (step === "voice" && ids && audioFile && voiceState === "idle" && !blocked) {
      void runVoiceClone();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step]);

  async function startConsent() {
    if (!ids) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/avatar/consent", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ groupId: ids.groupId }),
      });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (j.error === "heygen_not_configured") {
          setBlocked(j.message || "The avatar engine is not connected yet.");
          return;
        }
        throw new Error(engineErrorMessage(j, "Consent could not be started."));
      }
      setConsentUrl(j.consentUrl);
      window.open(j.consentUrl, "_blank", "noopener");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  // Poll training + consent status while on the status step.
  useEffect(() => {
    if (step !== "status" || !ids) return;
    let alive = true;
    async function poll() {
      try {
        const res = await fetch(
          `/api/avatar/status?lookId=${encodeURIComponent(ids!.avatarId)}&groupId=${encodeURIComponent(ids!.groupId)}`
        );
        const j = await res.json().catch(() => ({}));
        if (!alive) return;
        if (!res.ok) {
          if (j.error === "heygen_not_configured") setBlocked(j.message || "The avatar engine is not connected yet.");
          return;
        }
        setTraining(j.trainingStatus || "processing");
        setConsentStatus(j.consentStatus);
        if (j.error) setTrainError(typeof j.error === "string" ? j.error : j.error.message || JSON.stringify(j.error));
      } catch { /* keep polling */ }
    }
    poll();
    const iv = setInterval(poll, 10000);
    return () => { alive = false; clearInterval(iv); };
  }, [step, ids]);

  const stepLabels =
    method === "photo" || ids?.kind === "photo"
      ? ["1. Choose & prepare", "2. Upload", "3. Review & create", "4. Voice clone", "5. Training"]
      : ["1. Choose & prepare", "2. Record or upload", "3. Review & create", "4. Consent", "5. Training"];
  const stepKeys: Step[] = ["intro", "capture", "review", method === "photo" || ids?.kind === "photo" ? "voice" : "consent", "status"];
  const stepIndex = stepKeys.indexOf(step);
  const ready = training === "completed";
  const captureOk =
    method === "record"
      ? true
      : method === "video"
        ? Boolean(videoVal?.ok)
        : Boolean(photoVal?.ok && audioVal?.ok && permission);

  return (
    <div className="flow">
      <h1>Create your avatar</h1>
      <p className="sub">
        Record once — or upload a video or photo you already have. Your avatar and voice
        clone are made here, on this page.
      </p>

      <ul className="progress-steps">
        {stepLabels.map((label, i) => (
          <li key={label} className={i === stepIndex ? "active" : i < stepIndex ? "done" : ""}>
            {i < stepIndex && <IconCheck size={13} />}
            {label}
          </li>
        ))}
      </ul>

      {ids && step === "intro" && (
        <div className="ok-box">
          This browser already started an avatar.{" "}
          <button className="btn secondary" onClick={() => setStep("status")}>Check its status</button>
        </div>
      )}

      {error && <div className="error-box">{error}</div>}
      {blocked && (
        <div className="notice">
          <strong>Avatar engine not connected yet.</strong> {blocked} Your files stay in this
          browser tab — nothing was uploaded.
          {blobUrl && <> <a href={blobUrl} download="my-avatar-recording.webm">Download my recording</a></>}
        </div>
      )}

      {step === "intro" && (
        <div className="panel">
          <h2>Choose how to make your avatar</h2>
          <div className="method-cards">
            <button type="button" className={`method-card${method === "record" ? " selected" : ""}`} onClick={() => setMethod("record")} aria-pressed={method === "record"}>
              <span className="method-check"><IconCheckCircle size={18} /></span>
              <span className="method-icon"><IconVideo size={21} /></span>
              <strong>Record with your camera</strong>
              <span className="desc">Talk for about 2 minutes, here on this page. Your avatar and your voice are both made from this one video. Best quality.</span>
            </button>
            <button type="button" className={`method-card${method === "video" ? " selected" : ""}`} onClick={() => setMethod("video")} aria-pressed={method === "video"}>
              <span className="method-check"><IconCheckCircle size={18} /></span>
              <span className="method-icon"><IconUpload size={21} /></span>
              <strong>Upload a video</strong>
              <span className="desc">Already have a video of yourself talking? Upload it instead of recording. Same result — avatar and voice from your video.</span>
            </button>
            <button type="button" className={`method-card${method === "photo" ? " selected" : ""}`} onClick={() => setMethod("photo")} aria-pressed={method === "photo"}>
              <span className="method-check"><IconCheckCircle size={18} /></span>
              <span className="method-icon"><IconImage size={21} /></span>
              <strong>Upload a photo + voice recording</strong>
              <span className="desc">No video? Upload one clear photo of your face and a short voice recording (MP3 or WAV, about 1 minute). The avatar is made from the photo and speaks with your cloned voice.</span>
            </button>
          </div>

          {method === "record" && (
            <ul>
              <li>Find a <strong>quiet room</strong> with good light on your face.</li>
              <li>Put the camera at eye level. Your face should stay in the picture the whole time.</li>
              <li>Talk naturally for <strong>about 2 minutes</strong>. No music in the background.</li>
              <li>Do not know what to say? Read the sample script below — it is written for this.</li>
            </ul>
          )}
          {method === "video" && (
            <ul>
              <li>The video must show <strong>only you</strong>, facing the camera, talking — with your voice clearly audible.</li>
              <li><strong>15 seconds to 10 minutes</strong> long (about 2 minutes is ideal), MP4, WebM or MOV. HD (1280x720 or more) gives the sharpest avatar, but smaller videos are accepted.</li>
              <li>We check the file on this page before upload and tell you exactly what to fix if something is wrong.</li>
            </ul>
          )}
          {method === "photo" && (
            <ul>
              <li>Photo: one clear, front-facing photo of your face, at least <strong>512x512</strong>, good light, only you in the picture.</li>
              <li>Voice: an <strong>MP3 or WAV</strong> recording of you talking — at least 30 seconds, about 1 minute is best, quiet room.</li>
              <li>We check both files on this page before upload and tell you exactly what to fix if something is wrong.</li>
            </ul>
          )}

          <label className="field" htmlFor="fullname">Your name (used to name your avatar)</label>
          <input id="fullname" type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Sazzad Hossain" />
          {method === "record" && (
            <>
              <p className="small">Sample script — read it slowly, like you are talking to a friend:</p>
              <div className="script-box">{SAMPLE_SCRIPT}</div>
            </>
          )}
          <div className="row">
            <button className="btn" onClick={() => setStep("capture")}>
              {method === "record" ? "I am ready — open the camera" : "Continue to upload"}
            </button>
          </div>
        </div>
      )}

      {step === "capture" && method === "record" && (
        <div className="panel">
          <h2>Record your 2 minutes</h2>
          <video ref={liveRef} className="preview" autoPlay muted playsInline />
          <div className="row">
            {!recording ? (
              <button className="btn" onClick={startRecording}><span className="rec-dot" /> Start recording</button>
            ) : (
              <>
                <button className="btn danger" onClick={stopRecording}><span className="stop-square" /> Stop</button>
                <span className="timer">{fmt(seconds)} / 2:30</span>
              </>
            )}
            <button className="btn secondary" onClick={() => { stopRecording(); setStep("intro"); }}>Back</button>
          </div>
          <p className="small">
            Tip: about 2 minutes is best. The recording stops by itself at 2:30.
            {recording && seconds < 15 ? " Keep going — at least 15 seconds are needed." : ""}
          </p>
        </div>
      )}

      {step === "capture" && method === "video" && (
        <div className="panel">
          <h2>Upload your video</h2>
          <p className="small">A video of you talking to the camera. We check it here first — nothing is uploaded until every check passes.</p>
          <DropBox
            boxKey="video" drag={drag} setDrag={setDrag}
            icon={<IconVideo size={26} />}
            title="Drop your video here, or tap to choose"
            hint="MP4, WebM or MOV · up to 200 MB"
            accept="video/mp4,video/webm,video/quicktime,.mp4,.webm,.mov"
            fileName={videoFile?.name}
            onFile={(f) => void pickVideo(f)}
          />
          {checking === "video" && <p className="small">Checking your video…</p>}
          {videoUrl && <video className="preview" src={videoUrl} controls playsInline />}
          {videoVal && <CheckList v={videoVal} />}
          {videoVal && !videoVal.ok && (
            <div className="notice">This video does not meet the requirements yet. Please fix the failed items above and upload again.</div>
          )}
          <div className="row">
            <button className="btn" disabled={!videoVal?.ok} onClick={() => setStep("review")}>Use this video</button>
            <button className="btn secondary" onClick={() => setStep("intro")}>Back</button>
          </div>
        </div>
      )}

      {step === "capture" && method === "photo" && (
        <div className="panel">
          <h2>Upload your photo and voice</h2>
          <p className="small">We check both files here first — nothing is uploaded until every check passes.</p>

          <h3><IconImage size={18} /> 1. Your photo</h3>
          <DropBox
            boxKey="photo" drag={drag} setDrag={setDrag}
            icon={<IconImage size={26} />}
            title="Drop your photo here, or tap to choose"
            hint="JPEG, PNG or WebP · up to 20 MB"
            accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
            fileName={photoFile?.name}
            onFile={(f) => void pickPhoto(f)}
          />
          {checking === "photo" && <p className="small">Checking your photo…</p>}
          {photoUrl && <img className="preview-photo" src={photoUrl} alt="Your uploaded photo" />}
          {photoVal && <CheckList v={photoVal} />}
          {photoVal && !photoVal.ok && (
            <div className="notice">This photo does not meet the requirements yet. Please fix the failed items above and upload again.</div>
          )}

          <h3><IconMic size={18} /> 2. Your voice recording</h3>
          <DropBox
            boxKey="audio" drag={drag} setDrag={setDrag}
            icon={<IconMic size={26} />}
            title="Drop your recording here, or tap to choose"
            hint="MP3 or WAV · about 1 minute of clear speech · up to 100 MB"
            accept="audio/mpeg,audio/wav,audio/x-wav,.mp3,.wav"
            fileName={audioFile?.name}
            onFile={(f) => void pickAudio(f)}
          />
          {checking === "audio" && <p className="small">Checking your recording…</p>}
          {audioUrl && <audio src={audioUrl} controls style={{ width: "100%" }} />}
          {audioVal && <CheckList v={audioVal} />}
          {audioVal && !audioVal.ok && (
            <div className="notice">This recording does not meet the requirements yet. Please fix the failed items above and upload again.</div>
          )}

          <label className="perm-check">
            <input type="checkbox" checked={permission} onChange={(e) => setPermission(e.target.checked)} />{" "}
            This photo and voice are of me — or I have this person&apos;s clear permission to clone their face and voice.
          </label>

          <div className="row">
            <button className="btn" disabled={!captureOk} onClick={() => setStep("review")}>Continue</button>
            <button className="btn secondary" onClick={() => setStep("intro")}>Back</button>
          </div>
        </div>
      )}

      {step === "review" && (
        <div className="panel">
          <h2>Check everything, then create</h2>
          {method === "record" && blobUrl && (
            <>
              <video className="preview" src={blobUrl} controls playsInline />
              <p className="small">Length: {fmt(seconds)} · Size: {(blob!.size / 1024 / 1024).toFixed(1)} MB</p>
              {seconds < 15 && (
                <div className="notice">This recording is very short. The avatar engine needs at least 15 seconds, and about 2 minutes works best. Please record again.</div>
              )}
            </>
          )}
          {method === "video" && videoUrl && (
            <>
              <video className="preview" src={videoUrl} controls playsInline />
              <p className="small">
                {videoFile?.name} · {videoVal?.durationSec ? `Length: ${fmt(Math.round(videoVal.durationSec))} · ` : ""}Size: {((videoFile?.size ?? 0) / 1024 / 1024).toFixed(1)} MB · All checks passed
              </p>
            </>
          )}
          {method === "photo" && (
            <>
              {photoUrl && <img className="preview-photo" src={photoUrl} alt="Your uploaded photo" />}
              {audioUrl && <audio src={audioUrl} controls style={{ width: "100%" }} />}
              <p className="small">Photo and voice recording both passed the checks</p>
            </>
          )}
          <div className="row">
            <button
              className="btn"
              disabled={busy || (method === "record" && seconds < 15)}
              onClick={createAvatar}
            >
              {busy ? <><span className="spinner" /> Working…</> : ids?.kind === "photo" && method === "photo" ? "Continue to voice clone" : "Create my avatar"}
            </button>
            {method === "record" && (
              <button className="btn secondary" disabled={busy} onClick={() => { setBlob(null); setBlobUrl(null); setStep("capture"); }}>
                Record again
              </button>
            )}
            {method !== "record" && (
              <button className="btn secondary" disabled={busy} onClick={() => setStep("capture")}>
                Change my files
              </button>
            )}
            {method === "record" && blobUrl && (
              <a className="btn secondary" href={blobUrl} download="my-avatar-recording.webm">Download the video</a>
            )}
          </div>
          {uploadPct !== null && (
            <div style={{ marginTop: 14 }}>
              <progress value={uploadPct} max={100} />
              <p className="small">Uploading… {uploadPct}%</p>
            </div>
          )}
          <p className="small">
            When you click “Create my avatar”, your file uploads directly to secure storage
            (it does not pass through our web server) and the avatar is created from it.
            {method === "photo"
              ? " Then your voice clone is made from your recording. No consent page is needed for a photo avatar — your permission was confirmed on this page."
              : " Your voice clone is made from the same video, and one short consent recording comes next."}
          </p>
        </div>
      )}

      {step === "consent" && (
        <div className="panel">
          <h2>One short consent recording</h2>
          <p>
            Your avatar is now being prepared. Before it can be used, the law and our engine
            need proof that <strong>you</strong> agreed to be cloned. This takes about a minute:
            a secure page opens, you read a short statement on camera, and you come straight
            back here. No account or password is needed on that page.
          </p>
          <div className="row">
            <button className="btn" disabled={busy} onClick={startConsent}>
              {busy ? <><span className="spinner" /> Opening…</> : "Record my consent"}
            </button>
            <button className="btn secondary" onClick={() => setStep("status")}>I finished — check status</button>
          </div>
          {consentUrl && <p className="small">Consent page opened in a new tab. If it did not open, <a href={consentUrl} target="_blank" rel="noreferrer">tap here</a>.</p>}
        </div>
      )}

      {step === "voice" && (
        <div className="panel">
          <h2>Cloning your voice</h2>
          {voiceState === "failed" ? (
            <>
              <div className="error-box">{voiceError}</div>
              <div className="row">
                <button className="btn" onClick={() => { setVoiceState("idle"); setStep("capture"); }}>
                  Upload a different recording
                </button>
              </div>
            </>
          ) : (
            <>
              <p>
                Your photo avatar is being prepared, and your voice recording is now being
                turned into your cloned voice. This usually takes under a minute.
              </p>
              {uploadPct !== null && (
                <div style={{ marginTop: 14 }}>
                  <progress value={uploadPct} max={100} />
                  <p className="small">Uploading your voice recording… {uploadPct}%</p>
                </div>
              )}
              <p className="small">Please keep this page open…</p>
            </>
          )}
        </div>
      )}

      {step === "status" && (
        <div className="panel">
          <h2>Your avatar status</h2>
          {!ids ? (
            <p>No avatar was started in this browser yet. <a href="/avatar">Start from the beginning</a>.</p>
          ) : ready ? (
            <div className="ok-box">
              <IconCheckCircle size={17} /> <strong>Your avatar is ready.</strong>{" "}
              {ids.kind === "photo"
                ? "Your cloned voice is ready too. Next step: your first weekly content plan."
                : <>Your cloned voice is ready at the same time.
                  {consentStatus && consentStatus !== "accepted" ? " Your consent is still being confirmed — videos can be made once it shows accepted." : " Next step: your first weekly content plan."}</>}
            </div>
          ) : (
            <>
              <p>Training: <strong>{training}</strong>{consentStatus ? <> · Consent: <strong>{consentStatus}</strong></> : null}</p>
              <p className="small">Training usually takes a few minutes. This page checks again every 10 seconds — you can keep it open.</p>
              {trainError && <div className="error-box">The engine reported a problem: {trainError}</div>}
              {training === "failed" && (
                <div className="row">
                  <button className="btn" onClick={() => setStep("intro")}>Start again</button>
                </div>
              )}
            </>
          )}
          {ids && (
            <p className="small">
              Avatar ID: <code>{ids.avatarId}</code>
              <br />Group ID: <code>{ids.groupId}</code>
              {ids.voiceId && <><br />Voice ID: <code>{ids.voiceId}</code></>}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
