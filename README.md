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
