#!/usr/bin/env python3
"""
stock.py — StockProvider for the PBaaS hybrid pipeline (B-roll blocks).

  * pexels: searches Pexels Videos with PEXELS_API_KEY from the
    environment (a free key from pexels.com/api — Sazzad has not
    created one yet). If the key exists, it downloads one matching
    clip per B-roll block. If there is NO key, it returns None and the
    pipeline falls back to slides/graphics for that block, logging the
    fallback in the report. No key is ever invented or hardcoded.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path


class StockProvider:
    name = "base"

    def search_clip(self, query: str, workdir: Path) -> Path | None:
        raise NotImplementedError

    def warnings(self) -> list[str]:
        return []


class PexelsProvider(StockProvider):
    name = "pexels"
    API = "https://api.pexels.com/videos/search"

    def __init__(self):
        self.api_key = os.environ.get("PEXELS_API_KEY", "").strip()

    def available(self) -> bool:
        return bool(self.api_key)

    def warnings(self) -> list[str]:
        if not self.available():
            return ["Stock provider 'pexels' inactive: PEXELS_API_KEY is "
                    "not set, so B-roll blocks use slides/graphics instead. "
                    "A free key from pexels.com/api activates real stock clips."]
        return []

    def search_clip(self, query: str, workdir: Path) -> Path | None:
        if not self.available():
            return None
        params = urllib.parse.urlencode({
            "query": query, "per_page": 5, "orientation": "portrait",
        })
        req = urllib.request.Request(
            f"{self.API}?{params}",
            headers={"Authorization": self.api_key})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
        videos = data.get("videos") or []
        if not videos:
            return None
        # Prefer a portrait mp4 file of moderate size.
        best = None
        for v in videos:
            for f in v.get("video_files", []):
                if f.get("file_type") != "video/mp4":
                    continue
                w, h = f.get("width") or 0, f.get("height") or 0
                if h >= w and 480 <= w <= 1080:
                    best = f
                    break
            if best:
                break
        if not best:
            return None
        out = workdir / f"stock_{abs(hash(query)) % 99999}.mp4"
        urllib.request.urlretrieve(best["link"], out)
        return out if out.exists() and out.stat().st_size > 10_000 else None


def get_provider(name: str = "pexels") -> StockProvider:
    if name == "pexels":
        return PexelsProvider()
    raise ValueError(f"unknown stock provider: {name}")
