# PBaaS Hybrid Video Pipeline

One command takes a **topic** and produces **one complete final video**
in Sazzad's 5-block hybrid structure:

| Block | Time share | Screen |
|---|---|---|
| 1 | 20% | **Avatar** — opening / hook |
| 2 | 30% | B-roll — slides / animation / stock |
| 3 | 10% | **Avatar** — key point |
| 4 | 30% | B-roll — slides / animation / stock |
| 5 | 10% | **Avatar** — finish + call to action |

Avatar total **40%**, B-roll total **60%**. **One single voice narrates
the whole video** — the avatar blocks lip-sync to their piece of that
one narration, and the B-roll blocks play their piece as voice-over.

Strategy (Sazzad, 2026-12-08): build and test the whole system with
**free tools first** — rough quality is acceptable while proving the
system. Paid APIs swap in later, per step, behind the same provider
interfaces. Nothing in the pipeline hardcodes a vendor.

## Run it

```bash
cd pipeline
./setup.sh            # one-time: venv + free Piper voice model + face photo
.venv/bin/python run.py --topic "how small businesses can get more customers with AI"
```

Output lands in `pipeline/output/<run-id>/`:

- `final.mp4` — the complete video (720×1280 portrait, captions burned
  on every block, loudness-normalised)
- `report.json` — providers used per step, per-block measured
  durations and shares, fallbacks and warnings
- `blocks.json` — the split script
- `work/` — every intermediate (block wavs, avatar clips, slides)

Useful options:

```bash
.venv/bin/python run.py --topic "..." \
  --script template|groq|openai|auto \   # default auto
  --voice piper|file|chatterbox \   # default piper (PLACEHOLDER voice)
  --voice-file narration.wav \      # for --voice file (e.g. Colab clone)
  --avatar wav2lip|heygen \         # default wav2lip
  --stock auto|pixabay|pexels|off   # default auto (free key)
```

## Provider map — free today, paid later

| Step | File | Free today (default) | Paid swap-in later |
|---|---|---|---|
| Script | `script_gen.py` | `template` — structured topic templates, no key; `groq` — real AI script per topic (auto-used when `GROQ_API_KEY` is set; free key at console.groq.com, no card) | `openai` — GPT script (auto-used when `OPENAI_API_KEY` is set; takes priority over groq in auto mode) |
| Split | `splitter.py` | own code — word-share = time-share, sentence-snapped | — (no vendor) |
| Voice | `voice.py` | `piper` — local TTS, **placeholder voice, not a clone**; `file` — your own full narration wav (e.g. a Chatterbox clone from Colab), cut by the audio plan | HeyGen twin voice / ElevenLabs |
| Avatar | `avatar.py` | `wav2lip` — CPU lip-sync from one photo, **testing only** | `heygen` — HeyGen digital twin speaks the block text in its cloned voice (`HEYGEN_API_KEY` + `HEYGEN_AVATAR_ID`; engine pinned to `avatar_iii` — the v3 default `avatar_iv` costs ~8x more; paid job ids are sidecar-saved so retries never double-pay) |
| Stock B-roll | `stock.py` | `pixabay` — active when `PIXABAY_API_KEY` is set (free key, pixabay.com/api/docs); `pexels` also wired (new-key issuance paused Dec 2026). No key → blocks fall back to slides/graphics, logged | Free already; paid stock optional |
| Slides/graphics | `visuals.py` | own code — PIL slides + animated bar chart | Remotion templates (nicer motion design) |
| Assembly | `assemble.py` | own code — FFmpeg concat, captions, loudnorm | — (no vendor) |

## How the pieces fit

1. **Script** — a provider returns a structured script (hook, 3 points,
   key point, benefits, CTA) written in speaking order.
2. **Split** — `splitter.split_script` cuts it into the 5 blocks by
   word share (≈ time share at ~140 wpm), snapped to sentence ends.
   The same math (`splitter.audio_plan`) maps blocks onto one full
   narration recording.
3. **Voice** — one provider produces one wav per block, all from the
   same voice/source. Piper synthesises per block; `file` cuts a
   single recording; `chatterbox` is implemented but guarded (below).
4. **Avatar** — for blocks 1/3/5 the avatar provider renders a
   lip-synced clip driven by that block's wav.
5. **B-roll** — for blocks 2/4: a stock clip if a stock key is set
   and a match is found, else branded slides + an animated chart,
   timed to the block's sentences.
6. **Assemble** — FFmpeg composites avatar clips on the branded
   canvas, lays narration under B-roll, burns captions on all blocks,
   concatenates, normalises loudness, fades in/out.

## Honest limits (read before judging output quality)

- **Piper is a placeholder voice.** It is a generic male TTS voice —
  NOT Sazzad's clone. It exists so the system can be tested end to end
  today. The real clone path is: Chatterbox on Colab (proven Dec 2026)
  → `--voice file`, or the HeyGen twin voice later. `report.json`
  always carries this warning when Piper is used.
- **Chatterbox cannot run on this VM.** Install attempts failed in
  Dec 2026 (multi-GB torch downloads timing out) and it needs a
  GPU-capable environment. `--voice chatterbox` raises a clear error
  here instead of faking audio.
- **Wav2Lip quality is rough.** Frozen head (one still photo — no
  movement, no blinking), softer/blurrier mouth area. Its licence also
  prohibits commercial use. It proves the pipeline; HeyGen is the
  production engine.
- **Stock clips are inactive until a free stock key exists.**
  Without `PIXABAY_API_KEY` (or `PEXELS_API_KEY`), B-roll blocks use
  slides/graphics (logged in `report.json`). Get a free key at
  pixabay.com/api/docs and export
  it in the environment — no code change needed.
- **Template scripts are templates.** Wording is fixed per topic
  family (a "getting customers" family and a generic family) — any
  other topic gets the same generic video. The Groq provider (free
  key) or the OpenAI provider removes this limit: a real AI writes
  the script for the actual topic, and the slides, chart bars, voice,
  avatar and captions all follow it, because every step reads the
  script's structured fields. The chart bars now come from the
  script too (AI providers supply them; templates use defaults).
- The Wav2Lip install (venv + 436 MB checkpoint) is **reused in
  place** from `~/workspace/opensource-test/wav2lip/` — it is not
  copied into this repo. Override with `WAV2LIP_HOME`. The avatar face
  photo resolves from `PB_FACE_IMAGE`, else `pipeline/assets/face.jpg`,
  else the Wav2Lip test install.

## Files

```
pipeline/
  run.py         CLI orchestrator + report.json writer
  script_gen.py  ScriptProvider: template | openai
  splitter.py    5-block splitter + narration audio plan
  voice.py       VoiceProvider: piper | file | chatterbox (guarded)
  avatar.py      AvatarProvider: wav2lip | heygen (production twin)
  stock.py       StockProvider: pixabay | pexels (key-gated, falls back cleanly)
  visuals.py     slides + animated chart + stock-clip shaping (PIL/FFmpeg)
  assemble.py    FFmpeg block rendering + final assembly
  setup.sh       one-time local setup
  requirements.txt
```
