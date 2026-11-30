# Avatar Onboarding — In-Website Design

**Product rule (set by Sazzad, 2026-11-30):** the customer does everything
inside the PBaaS website. They record their 2-minute video, create their
avatar and clone their voice **on our site**. They never visit HeyGen,
never create a HeyGen account, and never hear HeyGen's name.

HeyGen is only our background engine, called from our server with **our one
API key**. All customer avatars live in our HeyGen workspace.

Verified against HeyGen's official v3 API docs on 2026-11-30
(developers.heygen.com). Endpoint details below are from those docs, not
guessed.

## What the customer sees (screens)

1. **"Create your avatar" page** — explains the recording in simple words:
   quiet room, good light, face in frame, talk naturally for about 2 minutes.
   Shows a sample script they can read if they don't know what to say.
2. **Recorder** — the browser camera opens on our page (`getUserMedia` +
   `MediaRecorder`). Live preview, timer, stop/re-record. No app install.
3. **Review + upload** — they watch their recording, then click "Create my
   avatar". A progress bar shows the upload.
4. **Consent step** — one short detour (see "The one exception" below):
   a button "Record my consent" opens HeyGen's consent page, they record a
   short statement on camera, and it returns them to our site automatically.
5. **"Training" status page** — "Your avatar is being created, this takes a
   few minutes." Polls until ready, then: "Your avatar is ready ✅" with a
   preview. Their cloned voice is ready at the same time — it is automatic.

## What happens behind it (API sequence)

| # | Call | Who | Purpose |
| --- | --- | --- | --- |
| 1 | `POST /v3/assets/direct-uploads` | Our server | Create an upload: send filename, `content_type` (`video/webm` or `video/mp4`), exact `size_bytes`. Returns `asset_id` + presigned `upload_url` + `upload_headers`. |
| 2 | `PUT upload_url` | Customer's browser | The video bytes go **straight from the browser to storage (S3)** — they never pass through our server or HeyGen's API. Send every returned header unchanged, exactly `size_bytes` bytes, no API key on this call. Link valid 24 h. |
| 3 | `POST /v3/assets/{asset_id}/complete` | Our server | Finish the upload. The `asset_id` is usable immediately after this returns. |
| 4 | `POST /v3/avatars` | Our server | Create the twin: `{ "type": "digital_twin", "name": "<customer name>", "file": { "type": "asset_id", "asset_id": "..." } }`. Save from the reply: `avatar_item.id` (= the `avatar_id` we render with), `avatar_group.id` (the character; consent acts on it), and `avatar_item.default_voice_id` (**the cloned voice — created automatically from the same footage, no separate voice step**). |
| 5 | `POST /v3/avatars/{group_id}/consent` | Our server | Starts consent, returns a link (valid 24 h). We send the customer to it with a `reroute_url` pointing back to our site. Poll `GET /v3/avatars/{group_id}` for `consent_status`: `pending` → `accepted` / `rejected`. No webhook exists for consent. |
| 6 | `GET /v3/avatars/looks/{look_id}` | Our server | Poll training until the look's `status` is `completed` (usually a few minutes). Or use webhooks: `instant_avatar.success` / `instant_avatar.fail`. |
| 7 | `POST /v3/videos` | Our server | Render later content: `{ "type": "avatar", "avatar_id": <look id>, "voice_id": <cloned voice id>, "script": "...", "engine": { "type": "avatar_iii" } }`, then poll `GET /v3/videos/{video_id}`. A twin can render only when the look is `completed` **and** the group's consent is `accepted`. |

Notes from the docs that shape the build:

- Plain URL input for avatar creation is capped at **32 MB** and base64 at
  16 MB — a 2-minute 1080p recording is bigger than that, so **direct upload
  (step 1–3) is the required path**, up to 200 MB per video.
- Footage rules: 15–600 seconds (about 2 minutes recommended), long edge
  640–4096 px, mp4 or webm, one person facing the camera the whole time,
  face in frame from first frame to last, clear speech, no background music.
  The recorder page must guide the customer to these *before* recording.
- A failed look returns an `error`: `training_failed` (bad footage) or
  `moderation_failed` (failed content review), with a plain-language
  `error.message` we can show the customer.
- Consent rejection also returns a plain-language message we can show,
  and consent can be resubmitted with a fresh link.
- Keep the `asset_id` of every customer's source footage so it can be
  deleted later (deleting an avatar does not delete its source files).

## The one exception — consent

HeyGen requires proof that the person agreed to be cloned. There are three
levels, and only the first is open to normal accounts:

| Level | Flow | Available to |
| --- | --- | --- |
| 1. Record via webcam | Subject records a short statement on **HeyGen's hosted consent page** | All customers — **this is our path** |
| 2. Upload a consent video | We record the statement on our own site and upload it | Enterprise only |
| 3. Skip the flow | Consent waived under a signed indemnity agreement | Enterprise only |

So the honest product truth: **everything happens on our site except a
~1-minute consent recording on a HeyGen page**, which starts from our site
and returns to our site (`reroute_url`). The customer never needs a HeyGen
account or password for it — it is just a camera page behind a link.
If PBaaS later moves to a HeyGen Enterprise contract, Level 2 removes even
this detour and consent is recorded inside our site like the main video.

## Costs (charged to OUR HeyGen wallet, never the customer's)

- Twin creation via API: **~$2.13 one time per customer** (published API
  price, checked Nov 2026). Includes the automatic voice clone.
- Video generation: per finished minute by engine — Avatar III **$0.60/min**,
  Avatar IV $4.83/min, Avatar V $7.20/min.
- Implication for pricing: a new customer's first month costs us ~$2.13 +
  their video minutes. Plan limits should be set in **minutes**
  (see BUILD_PLAN.md pricing warning).

## Data to store per customer (Supabase `avatars` table)

- `user_id`, `avatar_group_id`, `avatar_id` (look id), `voice_id`
  (the cloned voice from the create reply)
- `training_asset_id` (source footage, for later deletion)
- `training_status` (processing / completed / failed + error message)
- `consent_status` (pending / accepted / rejected) + `consent_at`
- `engine` chosen for this customer

## Security rules

- The HeyGen API key lives **only on our server** (env var / secret store).
  It is never sent to the browser. The browser only receives the one-time
  presigned `upload_url` for its own video.
- A customer can only ever see and use their own avatar/voice IDs —
  every render request is checked against the logged-in user's row.
- We keep our own consent record (timestamp + HeyGen `consent_status`)
  per customer, in our database.

## What this replaces

The Week 0 proof scripts (`proof/`) used the old v2 API and a dashboard-made
avatar. That was a founder-side test rig only. **The product is built on v3
as designed here.** (HeyGen has also marked the v2 generate endpoint Legacy,
sunset 2026-10-31 — another reason the product uses v3 from the start.)
