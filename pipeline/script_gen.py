#!/usr/bin/env python3
"""
script_gen.py — ScriptProvider for the PBaaS hybrid pipeline.

A ScriptProvider turns a topic into a structured Script sized for the
5-block hybrid format (see splitter.py). The narration order is always:

    hook -> point 1 -> point 2 -> KEY POINT -> point 3 -> benefits -> CTA

so the splitter's word-share cuts land the avatar blocks on the hook,
the key point, and the call to action.

Providers:
  * template (default, free, no key): a structured template with a small
    topic-aware point library. Honest limit: it is a template — wording
    is fixed per topic family, only the topic phrase changes.
  * openai: uses the OpenAI API when OPENAI_API_KEY is set (this is the
    paid-later swap-in). If the key is missing or the call fails, run.py
    falls back to template and logs the fallback in the report.
  * groq: uses the Groq API when GROQ_API_KEY is set — a FREE key, no
    card (console.groq.com). Same JSON script contract as openai, so
    every downstream step (split, voice, avatar, slides, chart) follows
    the AI-written script exactly as it does for a template script.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field

CTA_TEXT = ("Book your free fifteen minute call with me, "
            "and I will help you choose the right first step for your business.")


@dataclass
class Point:
    kicker: str                 # e.g. "WAY 1"
    title_lines: list[str]      # slide title (1-2 short lines)
    body_lines: list[str]       # slide body (short lines)
    sentence: str               # narration sentence(s) for this point


@dataclass
class Script:
    topic: str
    title_lines: list[str]                  # title slide lines
    hook: str                               # block 1 narration
    points: list[Point]                     # exactly 3
    key_point: str                          # block 3 narration
    benefits: str                           # closing narration of block 4
    cta: str = CTA_TEXT                     # block 5 narration
    stat_big: str = "24/7"
    stat_lines: list[str] = field(default_factory=lambda: ["Always working for you"])
    chart_title: str = "What changes"
    bars: list[tuple[str, float]] | None = None   # chart bars; None = defaults
    stock_queries: list[str] = field(default_factory=list)  # per B-roll block
    # Per B-roll block: {"type": "stock", "query": str} or
    # {"type": "animation"} — the script AI decides from what the
    # narration says in that block (Sazzad's rule, 2026-12-11).
    visual_plan: list[dict] = field(default_factory=list)
    provider: str = "template"

    def full_text(self) -> str:
        """The whole narration, in speaking order."""
        parts = [self.hook,
                 self.points[0].sentence,
                 self.points[1].sentence,
                 self.key_point,
                 self.points[2].sentence,
                 self.benefits,
                 self.cta]
        return " ".join(p.strip() for p in parts if p.strip())

    def chart_bars(self) -> list[tuple[str, float]]:
        if self.bars:
            return list(self.bars)
        return [("Replies faster", 0.92), ("Follows up better", 0.78),
                ("Wins customers", 0.98)]


class ScriptProvider:
    name = "base"

    def generate(self, topic: str) -> Script:
        raise NotImplementedError


class TemplateScriptProvider(ScriptProvider):
    """Free default. No key, no network. Topic-family templates."""

    name = "template"

    def generate(self, topic: str) -> Script:
        t = topic.strip()
        low = t.lower()
        if any(w in low for w in ("customer", "client", "sales", "sell", "grow", "lead")):
            return self._customers(t)
        return self._generic(t)

    # -- topic family: getting more customers ------------------------------
    def _customers(self, topic: str) -> Script:
        return Script(
            topic=topic,
            title_lines=["MORE CUSTOMERS", "with AI"],
            hook=("Hello, my name is Sazzad, and I am the founder of Noruva Labs. "
                  "I help founders and small businesses use AI tools in their daily work. "
                  "Today, let me show you exactly how small businesses can get "
                  "more customers with AI."),
            points=[
                Point(
                    kicker="WAY 1",
                    title_lines=["AI Chat", "Assistant"],
                    body_lines=["Answers customers in seconds,", "day and night"],
                    sentence=("The first way is an AI chat assistant on your website "
                              "and social pages. It answers customer questions in seconds, "
                              "day and night, so no enquiry ever waits. "
                              "And no lead is ever lost."),
                ),
                Point(
                    kicker="WAY 2",
                    title_lines=["Automatic", "Follow-Up"],
                    body_lines=["AI sends polite follow-ups", "and reminders for you"],
                    sentence=("The second way is automatic follow-up. AI sends polite "
                              "follow-up messages and reminders for you, so interested "
                              "customers never go cold. Most sales are lost simply "
                              "because replies come too late."),
                ),
                Point(
                    kicker="WAY 3",
                    title_lines=["AI Content", "Assistant"],
                    body_lines=["Plans and drafts your posts", "and offers every week"],
                    sentence=("The third way is an AI content assistant. It plans and "
                              "drafts your posts, offers, and campaigns every week, "
                              "so new customers keep finding you."),
                ),
            ],
            key_point=("Here is the key point: speed wins customers. "
                       "The business that replies first usually gets the sale."),
            benefits=("Businesses that reply faster, follow up better, and show up "
                      "consistently win more customers every single month. "
                      "You do not need a big team or a big budget to start."),
            stat_big="24/7",
            stat_lines=["Replies in seconds", "even while you sleep", "so nobody waits"],
            chart_title="What changes",
            provider=self.name,
        )

    # -- generic fallback family -------------------------------------------
    def _generic(self, topic: str) -> Script:
        phrase = topic[0].lower() + topic[1:] if topic else "working smarter with AI"
        return Script(
            topic=topic,
            title_lines=["3 AI TOOLS", "to start with"],
            hook=("Hello, my name is Sazzad, and I am the founder of Noruva Labs. "
                  "I help founders and small businesses use AI tools in their daily work. "
                  f"Today, let me show you {phrase}."),
            points=[
                Point(
                    kicker="TOOL 1",
                    title_lines=["AI Writing", "Assistant"],
                    body_lines=["Drafts emails and", "social posts in minutes"],
                    sentence=("Tool one is an AI writing assistant for emails and posts."),
                ),
                Point(
                    kicker="TOOL 2",
                    title_lines=["AI Meeting", "Assistant"],
                    body_lines=["Records your calls and", "writes clean summaries"],
                    sentence=("Tool two is an AI meeting assistant that records calls "
                              "and writes clean summaries."),
                ),
                Point(
                    kicker="TOOL 3",
                    title_lines=["AI Customer", "Assistant"],
                    body_lines=["Answers your customers", "day and night"],
                    sentence=("Tool three is an AI assistant that answers customers "
                              "day and night. It replies in seconds, even while "
                              "you sleep, so nobody waits."),
                ),
            ],
            key_point=("Here is the key point: together, these tools save you "
                       "several hours every week."),
            benefits=("Businesses using it reply faster, follow up better, "
                      "and win more customers every single month."),
            stat_big="24/7",
            stat_lines=["Replies in seconds", "even while you sleep", "so nobody waits"],
            chart_title="What changes",
            provider=self.name,
        )


def _script_prompt(topic: str) -> str:
    """The one prompt every AI script provider shares."""
    return (
        "Write a short spoken-video script for a founder's personal-brand video "
        f"on this topic: {topic!r}. The presenter is Sazzad, founder of Noruva Labs, "
        "who helps small businesses use AI tools. Total length 150-180 words. "
        "Return ONLY a JSON object with keys: title_lines (2 short strings), "
        "hook (2-3 sentences, includes his intro), points (exactly 3 objects with "
        "kicker, title_lines, body_lines, sentence), key_point (1-2 sentences), "
        "benefits (1-2 sentences), stat_big (short string like '24/7'), "
        "stat_lines (2-3 short strings), chart_title (short string), "
        "chart_bars (exactly 3 objects with label (short string, max 3 words) "
        "and value (a number between 0.5 and 1.0) — the bars must describe "
        "THIS topic's results, not generic ones), "
        "visual_plan (exactly 2 objects, one per B-roll block: block A "
        "narrates points 1-2, block B narrates point 3 + benefits. Each "
        "object decides what the viewer SEES while that narration plays: "
        "{type: 'stock', query: '2-4 word concrete scene a camera could "
        "film, from THIS topic world, e.g. dentist treating patient'} "
        "when the narration describes people, places or actions; or "
        "{type: 'animation'} when the narration gives numbers, results, "
        "a list or a comparison that a chart/slide shows better. The "
        "visual MUST match what the voice is saying in that block. "
        "Prefer one stock and one animation when both fit; never "
        "abstract query words like 'AI' or 'success'). "
        "Do NOT include a call to action; it is added separately."
    )


def _script_from_json(raw: dict, topic: str, provider_name: str) -> Script:
    """Build a Script from an AI provider's JSON. Raises on bad shape."""
    points = [Point(kicker=p["kicker"], title_lines=p["title_lines"],
                    body_lines=p["body_lines"], sentence=p["sentence"])
              for p in raw["points"][:3]]
    if len(points) != 3:
        raise RuntimeError(
            f"{provider_name} script did not return exactly 3 points")
    bars = None
    raw_bars = raw.get("chart_bars") or []
    parsed = []
    for b in raw_bars[:3]:
        try:
            parsed.append((str(b["label"])[:24],
                           min(1.0, max(0.05, float(b["value"])))))
        except (KeyError, TypeError, ValueError):
            continue
    if len(parsed) == 3:
        bars = parsed
    queries = [str(q).strip()[:60] for q in (raw.get("stock_queries") or [])
               if str(q).strip()][:2]
    plan = []
    for item in (raw.get("visual_plan") or [])[:2]:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "animation":
            plan.append({"type": "animation"})
        elif item.get("type") == "stock" and str(item.get("query", "")).strip():
            plan.append({"type": "stock",
                         "query": str(item["query"]).strip()[:60]})
    if not queries:
        queries = [p["query"] for p in plan if p["type"] == "stock"]
    return Script(
        topic=topic,
        title_lines=raw["title_lines"],
        hook=raw["hook"],
        points=points,
        key_point=raw["key_point"],
        benefits=raw["benefits"],
        stat_big=raw.get("stat_big", "24/7"),
        stat_lines=raw.get("stat_lines", []),
        chart_title=raw.get("chart_title", "What changes"),
        bars=bars,
        stock_queries=queries,
        visual_plan=plan,
        provider=provider_name,
    )


def _chat_json(url: str, api_key: str, model: str, prompt: str) -> dict:
    """One OpenAI-compatible chat call that must answer with a JSON object."""
    body = json.dumps({
        "model": model,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(
        url, data=body,
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json",
                 # Groq's firewall rejects Python's default urllib
                 # user-agent with 403 (proven 2026-12-10: same key,
                 # curl worked, urllib got 403). A normal browser-style
                 # user-agent passes.
                 "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) "
                                "AppleWebKit/537.36 (KHTML, like Gecko) "
                                "Chrome/124.0 Safari/537.36")})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        # Surface the provider's own error message (e.g. Groq's
        # "model not found") so report.json explains the failure
        # instead of a bare HTTP status. Error bodies carry no secrets.
        try:
            detail = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            detail = ""
        raise RuntimeError(
            f"HTTP {e.code} from script API: {detail or e.reason}") from e
    return json.loads(data["choices"][0]["message"]["content"])


class OpenAIScriptProvider(ScriptProvider):
    """Paid-later provider. Requires OPENAI_API_KEY in the environment."""

    name = "openai"
    url = "https://api.openai.com/v1/chat/completions"

    def __init__(self, model: str | None = None):
        self.api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    def available(self) -> bool:
        return bool(self.api_key)

    def generate(self, topic: str) -> Script:
        if not self.available():
            raise RuntimeError("OPENAI_API_KEY is not set")
        raw = _chat_json(self.url, self.api_key, self.model,
                         _script_prompt(topic))
        return _script_from_json(raw, topic, self.name)


class GroqScriptProvider(ScriptProvider):
    """Free provider. Requires GROQ_API_KEY (free at console.groq.com)."""

    name = "groq"
    url = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, model: str | None = None):
        self.api_key = os.environ.get("GROQ_API_KEY", "").strip()
        # Default verified against a live account's model list on
        # 2026-12-10: llama-3.3-70b-versatile is retired there (404);
        # openai/gpt-oss-120b is the strongest chat model available.
        self.model = model or os.environ.get(
            "GROQ_MODEL", "openai/gpt-oss-120b")

    def available(self) -> bool:
        return bool(self.api_key)

    def generate(self, topic: str) -> Script:
        if not self.available():
            raise RuntimeError(
                "GROQ_API_KEY is not set — get a free key at "
                "console.groq.com (no card needed)")
        raw = _chat_json(self.url, self.api_key, self.model,
                         _script_prompt(topic))
        return _script_from_json(raw, topic, self.name)


def get_provider(name: str = "auto") -> ScriptProvider:
    """Resolve a provider by name.

    'auto' = openai if its key exists, else groq if its key exists,
    else the free template.
    """
    if name == "template":
        return TemplateScriptProvider()
    if name == "openai":
        return OpenAIScriptProvider()
    if name == "groq":
        return GroqScriptProvider()
    if name == "auto":
        for cls in (OpenAIScriptProvider, GroqScriptProvider):
            p = cls()
            if p.available():
                return p
        return TemplateScriptProvider()
    raise ValueError(f"unknown script provider: {name}")
