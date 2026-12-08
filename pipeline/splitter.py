#!/usr/bin/env python3
"""
splitter.py — PBaaS hybrid-format script splitter.

Splits a narration script into timed blocks by WORD-COUNT share.
Spoken English averages ~140 words per minute, so a block's share of the
total word count is (approximately) its share of the total runtime:

    block_seconds ~= block_words / total_words * total_seconds
    total_seconds ~= total_words / WORDS_PER_MINUTE * 60

Default pattern is Sazzad's 5-block hybrid structure:

    Block 1   20%  AVATAR   opening / hook
    Block 2   30%  BROLL    B-roll / slides / animation
    Block 3   10%  AVATAR   key point
    Block 4   30%  BROLL    B-roll / slides / animation
    Block 5   10%  AVATAR   finish + call to action
    -----------------------------------------------
    Avatar total 40%, B-roll total 60%.

The same word-share math also produces the AUDIO PLAN: given the measured
duration of one full narration recording, each block's start/end time in
that recording is its cumulative word share of the total. That is how the
`file` voice provider cuts a single cloned-voice recording into blocks
that exactly match the script blocks.

Boundaries are snapped to the nearest sentence end so no block ever
starts or stops mid-sentence.

Stdlib only. No dependencies.
(Adapted from the proven splitter in opensource-test/hybrid-demo.)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

WORDS_PER_MINUTE = 140.0

AVATAR = "avatar"
BROLL = "broll"

# (share_of_total_words, block_type, label)
DEFAULT_PATTERN = [
    (0.20, AVATAR, "Opening / hook"),
    (0.30, BROLL, "B-roll / slides / animation"),
    (0.10, AVATAR, "Key point"),
    (0.30, BROLL, "B-roll / slides / animation"),
    (0.10, AVATAR, "Finish + call to action"),
]

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Block:
    index: int            # 1-based
    block_type: str       # "avatar" or "broll"
    label: str
    share: float          # target share of total words (0..1)
    text: str
    word_count: int = field(init=False)
    est_seconds: float = field(init=False)

    def __post_init__(self) -> None:
        self.word_count = len(self.text.split())
        self.est_seconds = self.word_count / WORDS_PER_MINUTE * 60.0

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "type": self.block_type,
            "label": self.label,
            "share": self.share,
            "words": self.word_count,
            "est_seconds": round(self.est_seconds, 1),
            "text": self.text,
        }


def sentences(text: str) -> list[str]:
    """Split text into sentences, keeping it simple and robust."""
    text = " ".join(text.split())  # normalise whitespace
    if not text:
        return []
    parts = _SENTENCE_END.split(text)
    return [p.strip() for p in parts if p.strip()]


def split_script(script, pattern=DEFAULT_PATTERN) -> list[Block]:
    """
    Split `script` into blocks following `pattern`.

    `script` is either a plain string, or an ordered list of
    (block_type, text) tuples whose texts are concatenated in order
    (the pattern still decides the final block boundaries and types).

    Returns a list of Block objects whose word shares approximate the
    pattern shares, with boundaries snapped to sentence ends.
    """
    if isinstance(script, (list, tuple)):
        text = " ".join(t for _t, t in script)
    else:
        text = str(script)

    sents = sentences(text)
    if not sents:
        return []

    total_words = sum(len(s.split()) for s in sents)
    n_blocks = len(pattern)

    # Target cumulative word count at the end of each block except the last.
    cumulative_targets = []
    acc = 0.0
    for share, _type, _label in pattern[:-1]:
        acc += share
        cumulative_targets.append(acc * total_words)

    # Walk sentences, closing a block when the running word count reaches
    # its target (sentence snapping = we only ever cut between sentences).
    # Guard: never let a later block end up empty — if the sentences that
    # remain exactly fill the blocks that remain, close the block now.
    blocks_text: list[list[str]] = [[] for _ in range(n_blocks)]
    block_idx = 0
    running = 0
    for i, sent in enumerate(sents):
        blocks_text[block_idx].append(sent)
        running += len(sent.split())
        if block_idx >= n_blocks - 1:
            continue
        sents_left = len(sents) - (i + 1)
        blocks_left = n_blocks - block_idx - 1
        if running >= cumulative_targets[block_idx] or sents_left <= blocks_left:
            block_idx += 1

    # Safety net: if a block still ended up empty, steal the last
    # sentence of the previous non-empty block.
    for j in range(n_blocks):
        if not blocks_text[j]:
            for k in range(j - 1, -1, -1):
                if len(blocks_text[k]) > 1:
                    blocks_text[j].insert(0, blocks_text[k].pop())
                    break

    blocks = []
    for i, ((share, btype, label), sents_in_block) in enumerate(zip(pattern, blocks_text)):
        blocks.append(Block(
            index=i + 1,
            block_type=btype,
            label=label,
            share=share,
            text=" ".join(sents_in_block),
        ))
    return blocks


def audio_plan(blocks: list[Block], total_seconds: float) -> list[dict]:
    """
    Map blocks onto one full narration recording of `total_seconds`.

    Returns one dict per block: {index, start, end, duration} in seconds,
    cut at cumulative word-share boundaries. Assumes roughly constant
    speaking pace (true for TTS and for a steady human read).
    """
    total_words = sum(b.word_count for b in blocks) or 1
    plan = []
    t = 0.0
    for b in blocks:
        dur = total_seconds * b.word_count / total_words
        plan.append({
            "index": b.index,
            "start": round(t, 3),
            "end": round(t + dur, 3),
            "duration": round(dur, 3),
        })
        t += dur
    if plan:
        plan[-1]["end"] = round(total_seconds, 3)
        plan[-1]["duration"] = round(total_seconds - plan[-1]["start"], 3)
    return plan


def summarise(blocks: list[Block]) -> dict:
    """Aggregate timing/type totals for a list of blocks."""
    total_words = sum(b.word_count for b in blocks)
    total_seconds = total_words / WORDS_PER_MINUTE * 60.0 if total_words else 0.0
    by_type: dict[str, float] = {}
    for b in blocks:
        by_type[b.block_type] = by_type.get(b.block_type, 0.0) + b.est_seconds
    return {
        "total_words": total_words,
        "total_est_seconds": round(total_seconds, 1),
        "seconds_by_type": {k: round(v, 1) for k, v in by_type.items()},
        "share_by_type": {
            k: (round(v / total_seconds, 3) if total_seconds else 0.0)
            for k, v in by_type.items()
        },
    }
