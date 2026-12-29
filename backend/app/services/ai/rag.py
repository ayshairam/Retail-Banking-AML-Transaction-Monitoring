"""Lightweight retrieval-augmented generation over the policy/FAQ knowledge base.

Documents in ``app/knowledge`` are split by heading into chunks and indexed with TF-IDF
(scikit-learn). Retrieved chunks are injected into prompts with their source titles so the
model can cite them and the UI can show them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

KB_DIR = Path(__file__).resolve().parents[2] / "knowledge"


@dataclass
class Chunk:
    source: str
    heading: str
    text: str


def _chunks() -> list[Chunk]:
    out: list[Chunk] = []
    for path in sorted(KB_DIR.glob("*.md")):
        title = path.stem.replace("_", " ").title()
        parts = re.split(r"\n(?=##\s)", path.read_text(encoding="utf-8"))
        for p in parts:
            heading = p.strip().splitlines()[0].lstrip("# ").strip() if p.strip() else title
            text = p.strip()
            if len(text) > 40:
                out.append(Chunk(source=title, heading=heading, text=text))
    return out


@lru_cache(maxsize=1)
def _index():
    chunks = _chunks()
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    matrix = vec.fit_transform([c.heading + " " + c.text for c in chunks])
    return chunks, vec, matrix


def retrieve(query: str, k: int = 3, sources: tuple[str, ...] | None = None, min_score: float = 0.05) -> list[dict]:
    chunks, vec, matrix = _index()
    sims = cosine_similarity(vec.transform([query]), matrix)[0]
    ranked = sorted(range(len(chunks)), key=lambda i: sims[i], reverse=True)
    out = []
    for i in ranked:
        c = chunks[i]
        if sims[i] < min_score:
            break
        if sources and c.source not in sources:
            continue
        out.append({"source": c.source, "heading": c.heading, "text": c.text, "score": round(float(sims[i]), 3)})
        if len(out) >= k:
            break
    return out
