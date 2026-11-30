# PBaaS — Build Plan (lean MVP)

Source: "Personal Branding as a Service (PBaaS)" white paper (Notion, Nov 2026).
This plan keeps the white paper's goal but cuts the MVP to the smallest version
that proves the full workflow with real customers.

## Core workflow to prove

Onboarding → Avatar creation → Content planning → Script generation →
Video generation → Editing (captions) → Approval → Publishing → Simple dashboard

**Avatar creation happens inside our website** (product rule, 2026-11-30):
the customer records their 2-minute video on our site, and our server creates
the avatar + voice clone through the HeyGen **v3** API. The customer never
visits HeyGen. Full design: [docs/AVATAR_ONBOARDING.md](AVATAR_ONBOARDING.md).

## Week 0 — Proof test (before any big build)

One manual end-to-end run, using API calls / small scripts only.
Note: the `proof/` scripts use the old v2 API and a dashboard-made avatar —
that is only the founder's test rig. The product flow is the in-website v3
design in AVATAR_ONBOARDING.md; the quality/cost questions are the same.

1. Record one 2-minute video.
2. HeyGen API: create avatar + voice clone.
3. GPT: write one script from a sample business profile.
4. HeyGen API: generate one video from the script.
5. FFmpeg: burn in captions.
6. YouTube API: upload as **private**.

Measure and record:

- Real cost per finished video (per minute, per avatar engine).
- Real avatar quality — would a customer pay for this?
- Real time from script to finished video.
- Which HeyGen engine is good enough (Avatar III is far cheaper per minute
  than Avatar IV / V — quality vs cost is the key decision).

If cost or quality fails here, the pricing and plan change before we build more.

## MVP scope (after the proof works)

In:

1. Signup + onboarding (Supabase Auth) — profile + business profile
   (niche, audience, expertise, goals, offers).
2. Avatar setup **inside our website** (HeyGen v3 API, see
   AVATAR_ONBOARDING.md): in-browser 2-minute recording, direct upload,
   digital twin + automatic voice clone, consent via HeyGen's hosted page
   with return to our site, training status page.
3. Weekly content plan + AI scripts, with an approve / edit screen.
4. Video generation as a background job (queue + HeyGen webhook for status).
5. Captions with FFmpeg, simple thumbnail.
6. Content calendar (simple list/queue) + publishing to **YouTube only**.
7. LinkedIn: generate the post text from each video; one-click publish to the
   user's **personal profile** only.
8. Simple dashboard: content queue, published links, basic status.
   No full analytics in MVP.

Out (Phase 2):

- Instagram / Facebook / TikTok publishing, Shorts/Reels clipping pipeline.
- Full analytics and lead tracking, AI chat assistant, templates, A/B testing.
- Team / multi-user features, multi-language, CRM integration.

## Known platform limits (checked Nov 2026 — plan around them)

1. **HeyGen cost is per minute**, and varies a lot by engine
   (about $0.60/min for Avatar III digital twin up to ~$7.20/min for Avatar V).
   Plan limits must be set in **minutes**, not just video counts, or the
   $29 Starter plan can lose money.
2. **YouTube upload quota:** a default Google Cloud project gets 10,000 quota
   units/day and one upload costs ~1,600 units — about **6 uploads/day for the
   whole platform**. Apply for a quota increase + pass the API audit early;
   uploads from an unaudited project may be locked to private.
3. **LinkedIn:** posting to a personal profile is self-serve
   (`w_member_social`). Posting to a company page needs the Community
   Management API — registered organisations only, after LinkedIn review.
   Member tokens last ~60 days, so users must reconnect periodically.
4. **Trust & disclosure:** avatar creation needs explicit consent, nothing
   publishes without customer approval, and AI-generated videos must carry
   the synthetic-content disclosure each platform requires.
5. **Consent lives on a HeyGen page (for now):** for non-enterprise accounts,
   the ~1-minute consent recording must happen on HeyGen's hosted consent
   page (our site links out and the user returns via `reroute_url`).
   Recording consent inside our own site is Enterprise-only. See
   AVATAR_ONBOARDING.md, "The one exception".
6. **Per-customer avatar cost:** creating one twin via the API costs about
   $2.13 one time (charged to our wallet, voice clone included) — count it
   in the first-month cost of every new customer.
7. **API version:** the product is built on HeyGen **v3**. The v2 generate
   endpoint is Legacy (sunset 2026-10-31); the `proof/` scripts still use
   it, the product must not.

## Data sketch (Supabase / Postgres)

- `profiles` — user, name, timezone
- `business_profiles` — niche, audience, expertise, goals, offers
- `avatars` — HeyGen avatar group id, avatar (look) id, cloned voice id,
  training asset id, training status, consent status + timestamp, engine
- `content_plans` — week, topics, status
- `scripts` — plan id, title, body, status (draft / approved / rejected)
- `video_jobs` — script id, HeyGen video id, status, cost, duration, file URL
- `publications` — video id, platform, platform post id, URL, status, scheduled at
- `social_accounts` — user, platform, access token (encrypted), expires at

## Success criteria (from the white paper)

- At least 5 real customers complete onboarding, create avatars, approve
  content and publish videos without major manual work.
- At least 80% of videos publish successfully.
- A user can go from signup to published video within 3 days.

## Principles

- Do not build our own video model — use HeyGen.
- Do not overengineer the MVP. Real automation, video quality, simplicity.
- Never fake a step: if a provider call fails, the status says so.
- Don't sell AI videos. Sell personal branding results.
