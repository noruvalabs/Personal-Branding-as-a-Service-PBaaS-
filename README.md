# Personal Branding as a Service (PBaaS)

**Turn your expertise into a personal brand — without recording, editing or writing every day.**

PBaaS is an AI-powered personal branding system for experts: founders, coaches,
consultants and other professionals who have knowledge but no time for content.

## How it works

1. **Record once, on our website** — the customer records a 2-minute video
   right in PBaaS with their browser camera. They never visit any other site
   and never need a HeyGen account.
2. **AI avatar** — our engine (HeyGen, in the background) creates a realistic
   avatar and a clone of their voice from that one recording
   (with explicit consent).
3. **Tell us about your business** — niche, expertise, audience, goals and offers.
4. **Weekly content plan** — AI prepares ideas, scripts and a publishing schedule.
5. **Review and approve** — nothing is published without the customer's approval.
6. **Automatic publishing** — approved videos and posts go out to YouTube, LinkedIn and social media.
7. **Dashboard** — views, followers, engagement and leads in one place.

One line: *the customer creates their AI avatar once, and the platform produces
and publishes content automatically, like a personal content team.*

## Target customers (first)

Founders, coaches and consultants in Bangladesh and other English-speaking
markets who are already selling services, are active on LinkedIn, and understand
the value of personal branding.

## Tech stack

| Part | Choice |
| --- | --- |
| Frontend | Next.js 14+ / React |
| Backend & database | Supabase (Auth, Postgres, Storage) |
| AI video generation | HeyGen API |
| AI content generation | OpenAI GPT |
| Video editing | Remotion / FFmpeg |
| Scheduling | Custom cron jobs (n8n / Make if needed) |
| Publishing | YouTube Data API v3, LinkedIn API (personal profiles first) |
| Analytics | YouTube Analytics API, LinkedIn API (limited) |

## Pricing (from the white paper — starting point, not validated)

| Plan | Price | Includes |
| --- | --- | --- |
| Starter | $29/mo | 5 AI videos, 5 LinkedIn posts, 1 long YouTube video |
| Growth | $79/mo | 15 AI videos, 15 LinkedIn posts, 4 long YouTube videos |
| Pro | $149/mo | 30 AI videos, 30 LinkedIn posts, 8 long YouTube videos |

> **Warning:** HeyGen charges per *minute* of generated video, not per video.
> Plan limits must be re-checked against real per-minute cost before selling.

## Build plan

See [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md) for the lean MVP plan, the Week 0
proof test, known platform limits (HeyGen cost, YouTube upload quota, LinkedIn
API rules) and the success criteria. The in-website avatar + voice-clone flow
is designed in [docs/AVATAR_ONBOARDING.md](docs/AVATAR_ONBOARDING.md).

## Branching workflow

- `main` — stable, foundation / releases only.
- `develop` — **integration branch. All work merges here.**
- Feature work happens on separate branches off `develop`
  (e.g. `feat/week0-proof`, `feat/onboarding`) and merges back into `develop`
  through pull requests.

## Status

Foundation only — no application code yet. First build step is the Week 0
proof test described in the build plan.

## Website (Next.js app, in this repo root)

First build of the product website (branch `feat/website-avatar-flow`):

- `/` — landing page: what PBaaS is, how it works, pricing.
- `/avatar` — the in-website avatar flow from
  [docs/AVATAR_ONBOARDING.md](docs/AVATAR_ONBOARDING.md). Three ways in:
  **record** with the in-browser camera (about 2 minutes), **upload a
  video** you already have, or **upload a photo + a voice recording**
  (photo avatar + instant voice clone; permission confirmed by a
  checkbox on our page, since the engine has no consent step for photo
  avatars). Uploaded files are checked in the browser first
  (`lib/validate-media.ts`: format, size, length, resolution, lighting,
  sound, face where the browser supports it) and a file that fails is
  refused with the exact fix and a re-upload request — nothing uploads
  until the checks pass. Then: review, direct upload (browser to
  storage, never through our server), consent step (video paths only),
  voice clone step (photo path), and a training status page that polls
  every 10 seconds.
- `app/api/avatar/*` — server routes that call the HeyGen **v3** API
  (direct-upload session, complete, create twin or photo avatar,
  consent, status, instant voice clone + voice status).
  The HeyGen key is read only from the server env var `HEYGEN_API_KEY`
  and is never sent to the browser.

Run it:

```bash
npm install
cp .env.example .env.local   # then put the real HEYGEN_API_KEY in .env.local
npm run dev                  # http://localhost:3000
```

Honest status: without `HEYGEN_API_KEY` the site runs fully, but the
"Create my avatar" step stops with a clear "avatar engine not connected
yet" message and offers to download the recording — nothing is faked.
The live HeyGen path is not tested yet: it needs the API key on the
server plus credit in the HeyGen API wallet. Login/accounts and the
database (Supabase) are the next build step; avatar IDs are kept in the
browser's local storage for now.
