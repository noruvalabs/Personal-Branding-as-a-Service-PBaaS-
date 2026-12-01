"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Step = "intro" | "record" | "review" | "consent" | "status";
type AvatarIds = { avatarId: string; groupId: string; voiceId?: string; assetId: string };

const SAMPLE_SCRIPT = `Hello, my name is [your name], and I help [your audience] with [your topic].
In this video I am creating my AI avatar, so I can share helpful videos every week
without sitting in front of a camera every time.
I will talk about the lessons I learn in my work, simple ideas my audience can use
right away, and stories from real projects.
Thank you for watching — this is my voice, my face, and my message.`;

const STEP_LABELS: { key: Step; label: string }[] = [
  { key: "intro", label: "1. Before you record" },
  { key: "record", label: "2. Record" },
  { key: "review", label: "3. Review & create" },
  { key: "consent", label: "4. Consent" },
  { key: "status", label: "5. Training" },
];

function fmt(sec: number) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export default function AvatarFlow() {
  const [step, setStep] = useState<Step>("intro");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [blocked, setBlocked] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploadPct, setUploadPct] = useState<number | null>(null);

  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);

  const [ids, setIds] = useState<AvatarIds | null>(null);
  const [consentUrl, setConsentUrl] = useState<string | null>(null);
  const [training, setTraining] = useState<string>("processing");
  const [consentStatus, setConsentStatus] = useState<string | null>(null);
  const [trainError, setTrainError] = useState<string | null>(null);

  const liveRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Resume: if this browser already created an avatar, offer the status step.
  useEffect(() => {
    try {
      const saved = localStorage.getItem("pbaas_avatar_ids");
      if (saved) setIds(JSON.parse(saved));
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
    if (step === "record") openCamera();
    return () => { if (step !== "record") stopCamera(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step]);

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

  async function createAvatar() {
    if (!blob) return;
    setBusy(true);
    setError(null);
    setBlocked(null);
    setUploadPct(null);
    try {
      const contentType = blob.type || "video/webm";
      const ext = contentType.includes("mp4") ? "mp4" : "webm";
      // 1) Ask our server for a presigned upload.
      const s1 = await fetch("/api/avatar/upload-session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename: `avatar-${Date.now()}.${ext}`, contentType, sizeBytes: blob.size }),
      });
      const j1 = await s1.json().catch(() => ({}));
      if (!s1.ok) {
        if (j1.error === "heygen_not_configured") {
          setBlocked(j1.message || "The avatar engine is not connected yet.");
          return;
        }
        throw new Error(j1.message || "Upload could not be started.");
      }
      // 2) Send the video bytes straight to storage from the browser.
      await new Promise<void>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("PUT", j1.uploadUrl);
        const headers = (j1.uploadHeaders || {}) as Record<string, string>;
        Object.entries(headers).forEach(([k, v]) => xhr.setRequestHeader(k, v));
        if (!headers["Content-Type"] && !headers["content-type"]) {
          xhr.setRequestHeader("Content-Type", contentType);
        }
        xhr.upload.onprogress = (e) => {
          if (e.lengthComputable) setUploadPct(Math.round((e.loaded / e.total) * 100));
        };
        xhr.onload = () => (xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new Error("Upload failed.")));
        xhr.onerror = () => reject(new Error("Upload failed (network)."));
        xhr.send(blob);
      });
      // 3) Complete the upload on our server.
      const s3 = await fetch("/api/avatar/complete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assetId: j1.assetId }),
      });
      if (!s3.ok) throw new Error("The upload could not be completed.");
      // 4) Create the twin (voice clone is automatic).
      const s4 = await fetch("/api/avatar/create", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assetId: j1.assetId, name: name.trim() || "PBaaS customer" }),
      });
      const j4 = await s4.json().catch(() => ({}));
      if (!s4.ok) throw new Error(j4.message || "Avatar creation could not be started.");
      const newIds: AvatarIds = {
        avatarId: j4.avatarId, groupId: j4.groupId, voiceId: j4.voiceId, assetId: j1.assetId,
      };
      setIds(newIds);
      try { localStorage.setItem("pbaas_avatar_ids", JSON.stringify(newIds)); } catch { /* ignore */ }
      setStep("consent");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
      setUploadPct(null);
    }
  }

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
        throw new Error(j.message || "Consent could not be started.");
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

  const stepIndex = STEP_LABELS.findIndex((s) => s.key === step);
  const ready = training === "completed";

  return (
    <div className="flow">
      <h1>Create your avatar</h1>
      <p className="sub">Record once, here on this page. Your avatar and voice clone are made from this one video.</p>

      <ul className="progress-steps">
        {STEP_LABELS.map((s, i) => (
          <li key={s.key} className={i === stepIndex ? "active" : i < stepIndex ? "done" : ""}>{s.label}</li>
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
          <strong>Avatar engine not connected yet.</strong> {blocked} Your recording is safe in this
          browser tab — you can download it below and use it as soon as the engine is connected.
          {blobUrl && <> <a href={blobUrl} download="my-avatar-recording.webm">Download my recording</a></>}
        </div>
      )}

      {step === "intro" && (
        <div className="panel">
          <h2>Before you record</h2>
          <ul>
            <li>Find a <strong>quiet room</strong> with good light on your face.</li>
            <li>Put the camera at eye level. Your face should stay in the picture the whole time.</li>
            <li>Talk naturally for <strong>about 2 minutes</strong>. No music in the background.</li>
            <li>Do not know what to say? Read the sample script below — it is written for this.</li>
          </ul>
          <label className="field" htmlFor="fullname">Your name (used to name your avatar)</label>
          <input id="fullname" type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Sazzad Hossain" />
          <p className="small">Sample script — read it slowly, like you are talking to a friend:</p>
          <div className="script-box">{SAMPLE_SCRIPT}</div>
          <div className="row">
            <button className="btn" onClick={() => setStep("record")}>I am ready — open the camera</button>
          </div>
        </div>
      )}

      {step === "record" && (
        <div className="panel">
          <h2>Record your 2 minutes</h2>
          <video ref={liveRef} className="preview" autoPlay muted playsInline />
          <div className="row">
            {!recording ? (
              <button className="btn" onClick={startRecording}>● Start recording</button>
            ) : (
              <>
                <button className="btn danger" onClick={stopRecording}>■ Stop</button>
                <span className="timer">{fmt(seconds)} / 2:30</span>
              </>
            )}
            <button className="btn secondary" onClick={() => { stopRecording(); setStep("intro"); }}>Back</button>
          </div>
          <p className="small">
            Tip: about 2 minutes is best. The recording stops by itself at 2:30.
            {seconds > 0 && seconds < 15 && !recording ? "" : ""}
            {recording && seconds < 15 ? " Keep going — at least 15 seconds are needed." : ""}
          </p>
        </div>
      )}

      {step === "review" && blobUrl && (
        <div className="panel">
          <h2>Watch your recording</h2>
          <video className="preview" src={blobUrl} controls playsInline />
          <p className="small">Length: {fmt(seconds)} · Size: {(blob!.size / 1024 / 1024).toFixed(1)} MB</p>
          {seconds < 15 && (
            <div className="notice">This recording is very short. The avatar engine needs at least 15 seconds, and about 2 minutes works best. Please record again.</div>
          )}
          <div className="row">
            <button className="btn" disabled={busy || seconds < 15} onClick={createAvatar}>
              {busy ? "Working…" : "Create my avatar"}
            </button>
            <button className="btn secondary" disabled={busy} onClick={() => { setBlob(null); setBlobUrl(null); setStep("record"); }}>
              Record again
            </button>
            <a className="btn secondary" href={blobUrl} download="my-avatar-recording.webm">Download the video</a>
          </div>
          {uploadPct !== null && (
            <div style={{ marginTop: 14 }}>
              <progress value={uploadPct} max={100} />
              <p className="small">Uploading your video… {uploadPct}%</p>
            </div>
          )}
          <p className="small">
            When you click “Create my avatar”, your video uploads directly to secure storage
            (it does not pass through our web server), and the avatar + voice clone are created
            from it. One short consent recording comes next.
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
              {busy ? "Opening…" : "Record my consent"}
            </button>
            <button className="btn secondary" onClick={() => setStep("status")}>I finished — check status</button>
          </div>
          {consentUrl && <p className="small">Consent page opened in a new tab. If it did not open, <a href={consentUrl} target="_blank" rel="noreferrer">tap here</a>.</p>}
        </div>
      )}

      {step === "status" && (
        <div className="panel">
          <h2>Your avatar status</h2>
          {!ids ? (
            <p>No avatar was started in this browser yet. <a href="/avatar">Start from the beginning</a>.</p>
          ) : ready ? (
            <div className="ok-box">
              ✅ <strong>Your avatar is ready.</strong> Your cloned voice is ready at the same time.
              {consentStatus && consentStatus !== "accepted" ? " Your consent is still being confirmed — videos can be made once it shows accepted." : " Next step: your first weekly content plan."}
            </div>
          ) : (
            <>
              <p>Training: <strong>{training}</strong>{consentStatus ? <> · Consent: <strong>{consentStatus}</strong></> : null}</p>
              <p className="small">Training usually takes a few minutes. This page checks again every 10 seconds — you can keep it open.</p>
              {trainError && <div className="error-box">The engine reported a problem: {trainError}</div>}
              {training === "failed" && (
                <div className="row">
                  <button className="btn" onClick={() => setStep("intro")}>Record a new video</button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
