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
"""

from __future__ import annotations

import json
import os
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


class OpenAIScriptProvider(ScriptProvider):
    """Paid-later provider. Requires OPENAI_API_KEY in the environment."""

    name = "openai"

    def __init__(self, model: str | None = None):
        self.api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    def available(self) -> bool:
        return bool(self.api_key)

    def generate(self, topic: str) -> Script:
        if not self.available():
            raise RuntimeError("OPENAI_API_KEY is not set")
        prompt = (
            "Write a short spoken-video script for a founder's personal-brand video "
            f"on this topic: {topic!r}. The presenter is Sazzad, founder of Noruva Labs, "
            "who helps small businesses use AI tools. Total length 150-180 words. "
            "Return ONLY a JSON object with keys: title_lines (2 short strings), "
            "hook (2-3 sentences, includes his intro), points (exactly 3 objects with "
            "kicker, title_lines, body_lines, sentence), key_point (1-2 sentences), "
            "benefits (1-2 sentences), stat_big (short string like '24/7'), "
            "stat_lines (2-3 short strings), chart_title (short string). "
            "Do NOT include a call to action; it is added separately."
        )
        body = json.dumps({
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }).encode()
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=body,
            headers={"Authorization": f"Bearer {self.api_key}",
                     "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())
        raw = json.loads(data["choices"][0]["message"]["content"])
        points = [Point(kicker=p["kicker"], title_lines=p["title_lines"],
                        body_lines=p["body_lines"], sentence=p["sentence"])
                  for p in raw["points"][:3]]
        if len(points) != 3:
            raise RuntimeError("OpenAI script did not return exactly 3 points")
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
            provider=self.name,
        )


def get_provider(name: str = "auto") -> ScriptProvider:
    """Resolve a provider by name. 'auto' = openai if a key exists, else template."""
    if name == "template":
        return TemplateScriptProvider()
    if name == "openai":
        return OpenAIScriptProvider()
    if name == "auto":
        p = OpenAIScriptProvider()
        return p if p.available() else TemplateScriptProvider()
    raise ValueError(f"unknown script provider: {name}")
