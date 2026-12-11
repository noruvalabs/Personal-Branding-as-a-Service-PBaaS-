#!/usr/bin/env python3
"""
stock.py — StockProvider for the PBaaS hybrid pipeline (B-roll blocks).

  * pixabay (default): searches Pixabay Videos with PIXABAY_API_KEY
    from the environment (free key from pixabay.com/api/docs).
  * pexels: searches Pexels Videos with PEXELS_API_KEY (free key from
    pexels.com/api — new-key issuance was paused when Sazzad tried on
    2026-12-10, so pixabay is the working default; pexels stays wired
    for if/when it reopens).

Either way: with a key, one matching clip is downloaded per B-roll
block; with NO key, search returns None and the pipeline falls back
to slides/graphics for that block, logging the fallback in the
report. No key is ever invented or hardcoded.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


class StockProvider:
    name = "base"

    def __init__(self):
        # URLs already used in this run — the same clip must never
        # appear in two blocks of one video.
        self.used_urls: set[str] = set()

    def search_clip(self, query: str, workdir: Path) -> Path | None:
        raise NotImplementedError

    def warnings(self) -> list[str]:
        return []


class PexelsProvider(StockProvider):
    name = "pexels"
    API = "https://api.pexels.com/videos/search"

    def __init__(self):
        super().__init__()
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
                if f.get("link") in self.used_urls:
                    continue
                w, h = f.get("width") or 0, f.get("height") or 0
                if h >= w and 480 <= w <= 1080:
                    best = f
                    break
            if best:
                break
        if not best:
            return None
        self.used_urls.add(best["link"])
        workdir.mkdir(parents=True, exist_ok=True)
        out = workdir / f"stock_{abs(hash(best['link'])) % 99999}.mp4"
        urllib.request.urlretrieve(best["link"], out)
        return out if out.exists() and out.stat().st_size > 10_000 else None


class PixabayProvider(StockProvider):
    name = "pixabay"
    API = "https://pixabay.com/api/videos/"

    def __init__(self):
        super().__init__()
        self.api_key = os.environ.get("PIXABAY_API_KEY", "").strip()

    def available(self) -> bool:
        return bool(self.api_key)

    def warnings(self) -> list[str]:
        if not self.available():
            return ["Stock provider 'pixabay' inactive: PIXABAY_API_KEY "
                    "is not set, so B-roll blocks use slides/graphics "
                    "instead. A free key from pixabay.com/api/docs "
                    "activates real stock clips."]
        return []

    def search_clip(self, query: str, workdir: Path) -> Path | None:
        if not self.available():
            return None
        params = urllib.parse.urlencode({
            "key": self.api_key, "q": query[:100],
            "per_page": 10, "safesearch": "true",
        })
        req = urllib.request.Request(
            f"{self.API}?{params}",
            headers={"User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) "
                                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                                    "Chrome/124.0 Safari/537.36")})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                detail = ""
            raise RuntimeError(
                f"Pixabay API HTTP {e.code}: {detail or e.reason}") from e
        hits = data.get("hits") or []
        if not hits:
            return None
        # Relevance gate: Pixabay sometimes returns unrelated clips
        # (live test: a black abstract clip for a dentist video).
        # Keep only hits whose tags share a real word with the query;
        # if none match, return None so the block uses slides instead
        # of wrong footage.
        words = {w for w in query.lower().replace("-", " ").split()
                 if len(w) > 2}
        if words:
            hits = [h for h in hits
                    if words & set((h.get("tags") or "").lower()
                                   .replace(",", " ").split())]
            if not hits:
                return None
        # Prefer a portrait file of moderate size; fall back to any
        # reasonable mp4 (the visuals step crops/shapes it to canvas).
        best = None
        fallback = None
        for hit in hits:
            for size in ("large", "medium", "small", "tiny"):
                f = (hit.get("videos") or {}).get(size) or {}
                url = f.get("url")
                if not url or url in self.used_urls:
                    continue
                w, h = f.get("width") or 0, f.get("height") or 0
                if h >= w and 480 <= w <= 1080:
                    best = url
                    break
                if fallback is None and 480 <= w <= 1920:
                    fallback = url
            if best:
                break
        url = best or fallback
        if not url:
            return None
        self.used_urls.add(url)
        workdir.mkdir(parents=True, exist_ok=True)
        out = workdir / f"stock_{abs(hash(url)) % 99999}.mp4"
        req = urllib.request.Request(url, headers={
            "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/124.0 Safari/537.36")})
        with urllib.request.urlopen(req, timeout=120) as resp:
            out.write_bytes(resp.read())
        return out if out.exists() and out.stat().st_size > 10_000 else None


def get_provider(name: str = "auto") -> StockProvider:
    """'auto' = pixabay if its key exists, else pexels if its key
    exists, else pixabay (inactive, slides fallback + warning)."""
    if name == "pixabay":
        return PixabayProvider()
    if name == "pexels":
        return PexelsProvider()
    if name == "auto":
        p = PixabayProvider()
        if p.available():
            return p
        px = PexelsProvider()
        return px if px.available() else p
    raise ValueError(f"unknown stock provider: {name}")
