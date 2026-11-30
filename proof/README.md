# Week 0 Proof Test

**Goal:** prove the whole PBaaS pipeline once, end to end, with one real
person, before building the platform:

```
2-min video → HeyGen avatar → GPT script → HeyGen video → captions → YouTube (private)
```

And measure the 3 numbers the business depends on:

1. **Real cost** per finished video
2. **Real quality** — would a customer pay for this avatar?
3. **Real time** from script to finished video

> **Scope note (2026-11-30):** this proof is the founder's test rig — it uses
> the old v2 API and an avatar made in the HeyGen dashboard, only to measure
> quality, cost and time. The **product** flow is different by design: the
> customer records and creates their avatar **inside our website** via the
> HeyGen v3 API — see `docs/AVATAR_ONBOARDING.md`. Nothing here is customer-facing.

## What you need (Sazzad — one time)

### 1. HeyGen account + API key (~10 minutes)

1. Sign up at https://www.heygen.com and open the dashboard.
2. Go to **Developers (icon in the left sidebar) → API keys** and copy your API key. It is shown only once — save it right away.
3. Top up the API wallet with **$5** (API use is pay-as-you-go and billed
   separately from any HeyGen plan — $5 is more than enough for this proof:
   one ~1-minute video costs roughly $0.60–$7.20 depending on avatar engine).

### 2. Create your avatar in the HeyGen dashboard (~10 minutes + training time)

For this proof we create the twin in the dashboard, because HeyGen's consent
step lives there. (Their newer v3 API can also create a twin from a video —
we automate that later, after this proof passes.)

1. In HeyGen: **Avatars → Create Avatar → Digital Twin** (video-based).
2. Record/upload your 2-minute video. For good training:
   - 15 seconds to 10 minutes long — **about 2 minutes is best**, 1080p
   - One person only, facing the camera the whole time, face always in frame
   - Clear speech, quiet room, no background music, good light
   - Talk naturally, as if explaining something to a customer
3. Complete HeyGen's **consent** step (it records you agreeing to be cloned).
4. Wait for training to finish. Your twin also gets a **cloned voice** from
   the same recording.

### 3. Put the keys in a local file (never in chat, never in Git)

In the repo root, copy `.env.example` to `.env.local` and fill in:

```
HEYGEN_API_KEY=...        (from step 1)
OPENAI_API_KEY=...        (optional — only for step 2 script generation)
```

`.env.local` is git-ignored. If you want me (Muse) to run the live proof
from my side instead of you running it locally, give me the key through the
secure vault form — do not paste it in chat.

## Run the proof

From the repo root:

```bash
cd proof

# 1. See your avatar_id and voice_id (needs HEYGEN_API_KEY)
python3 step1_list_assets.py

# 2. Make the script (needs OPENAI_API_KEY, or write output/script.txt by hand)
python3 step2_make_script.py            # uses sample_profile.json
#    — edit sample_profile.json first to be about YOU for a real test

# 3. Generate the video — dry run first (free), then live (spends credits)
python3 step3_generate_video.py --avatar-id YOUR_ID --voice-id YOUR_VOICE_ID --script output/script.txt
python3 step3_generate_video.py --avatar-id YOUR_ID --voice-id YOUR_VOICE_ID --script output/script.txt --live

# 4. Wait, download, and get the cost/time report (output/result.json)
python3 step4_poll_download.py

# 5. Optional: burn captions into the video (needs ffmpeg)
python3 step5_burn_captions.py

# 6. Optional: upload to YouTube as PRIVATE (setup below)
pip install -r requirements.txt
python3 step6_youtube_upload.py
```

Safety built in:

- Step 3 does nothing without `--live`, and prints the exact request first.
- Step 6 can **only** upload as private, and marks the video as synthetic
  content. Public publishing is a product feature, not a proof feature.
- Every step stops with a clear message if a key, file, or provider call is
  missing — no step fakes success.

### Step 6 one-time setup (Google)

1. https://console.cloud.google.com → create a project (e.g. `pbaas-proof`).
2. **APIs & Services → Library** → enable **YouTube Data API v3**.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID →
   Desktop app** → download the JSON → save it as `proof/client_secret.json`
   (git-ignored).
4. If the OAuth app is in "Testing" mode, add your Google account as a test
   user, or the sign-in will be refused.
5. First run of step 6 opens a browser — sign in with the Google account
   that owns the YouTube channel you want to test with.
   Remember: one upload costs ~1,600 of the project's 10,000 daily quota
   units (~6 uploads/day max) — fine for a proof, a real limit for the product.

## After the run — the decision

Fill in `proof/output/result.json` numbers and answer honestly:

| Question | Pass if |
| --- | --- |
| Cost per 1-min video | Low enough that a $29 plan with 5 videos still makes money |
| Avatar quality | You would post it on your own LinkedIn without embarrassment |
| Total time | Script → finished video in under ~30 minutes, no manual fixing |

If all three pass → build the MVP (see `docs/BUILD_PLAN.md`).
If cost fails → re-price by minutes or change engine before building.
If quality fails → the product idea changes (e.g. real recording + AI editing),
and we learned it for $5 instead of after 6 weeks of building.
