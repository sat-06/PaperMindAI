"""In-memory BM25 ranking and Reciprocal Rank Fusion for hybrid retrieval."""

from __future__ import annotations

import re
import unicodedata
from array import array
from collections import Counter
from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np

# Standard BM25 defaults: term frequency saturation and length normalization.
_K1 = 1.2
_B = 0.75

# Python's \w leaves out the vowel signs of Indic scripts, which would split words apart.
_WORD = r"(?:[^\W_]|[\u0900-\u0963\u0966-\u0DFF])+"
_TERM_RE = re.compile(rf"{_WORD}(?:[-_]{_WORD})*")
_PART_RE = re.compile(r"[-_]")

# RRF looks at ranks, not scores, so a passage that only shares these words with a
# question would otherwise count as much as one that shares a technical term.
_STOPWORDS = frozenset(
    "a about an and any are as at be been but by can could did do does for from had has have "
    "how i if in into is it its me my of on or our should so such than that the their them "
    "then there these they this those to was we were what when where which who whom whose why "
    "will with would you your".split()
)


def tokenize(text: str) -> list[str]:
    """Split text into case-folded terms. GPT-4 gives gpt, 4 and gpt4."""
    tokens: list[str] = []
    for term in _TERM_RE.findall(unicodedata.normalize("NFKC", text).casefold()):
        parts = _PART_RE.split(term)
        tokens.extend(part for part in parts if part not in _STOPWORDS)
        if len(parts) > 1:
            tokens.append("".join(parts))
    return tokens


class BM25Index:
    """BM25 over a fixed list of texts, identified by their position.

    Postings are kept in flat numpy arrays instead of one Python object per term and
    text, so the index stays small next to the 384-d embeddings.
    """

    def __init__(self) -> None:
        self._vocabulary: dict[str, int] = {}
        self._terms = array("i")
        self._positions = array("i")
        self._counts = array("i")
        self._lengths = array("i")
        self._offsets: np.ndarray | None = None
        self._posting_positions: np.ndarray | None = None
        self._posting_weights: np.ndarray | None = None

    def add(self, text: str) -> None:
        """Index the next text. Call finish() after the last one."""
        position = len(self._lengths)
        tokens = tokenize(text)
        self._lengths.append(len(tokens))
        for token, count in Counter(tokens).items():
            self._terms.append(self._vocabulary.setdefault(token, len(self._vocabulary)))
            self._positions.append(position)
            self._counts.append(count)

    def finish(self) -> None:
        """Group the postings by term and compute their BM25 weights."""
        import numpy as np

        terms = np.array(self._terms, dtype=np.int32)
        positions = np.array(self._positions, dtype=np.int32)
        counts = np.array(self._counts, dtype=np.float32)
        lengths = np.array(self._lengths, dtype=np.float32)
        self._terms = self._positions = self._counts = array("i")

        df = np.bincount(terms, minlength=len(self._vocabulary))
        idf = np.log1p((len(lengths) - df + 0.5) / (df + 0.5))
        mean_length = max(float(lengths.sum()) / max(len(lengths), 1), 1.0)
        norm = _K1 * (1 - _B + _B * lengths / mean_length)
        weights = idf[terms] * counts * (_K1 + 1) / (counts + norm[positions])

        order = np.argsort(terms, kind="stable")
        self._offsets = np.concatenate(([0], np.cumsum(df)))
        self._posting_positions = positions[order]
        self._posting_weights = weights[order].astype(np.float32)

    def rank(self, query: str, limit: int, allowed: np.ndarray | None = None) -> list[int]:
        """Return the positions of the best matching texts, best first.

        Texts without any query term are left out. `allowed` is a boolean mask that is
        applied before the limit. Equal scores keep the order of the texts.
        """
        import numpy as np

        scores = np.zeros(len(self._lengths), dtype=np.float32)
        # Sorted, because float sums depend on their order and set order varies between runs.
        for term in sorted({self._vocabulary[t] for t in tokenize(query) if t in self._vocabulary}):
            postings = slice(self._offsets[term], self._offsets[term + 1])
            scores[self._posting_positions[postings]] += self._posting_weights[postings]
        if allowed is not None:
            scores[~allowed] = 0
        matches = np.flatnonzero(scores)
        best = np.argsort(-scores[matches], kind="stable")[:limit]
        return matches[best].tolist()


def reciprocal_rank_fusion(rankings: Iterable[Sequence[int]], k: int) -> list[int]:
    """Order items by the sum of 1 / (k + rank) over the rankings that contain them.

    Ties keep the order in which the items first appear, so earlier rankings win.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    return sorted(scores, key=scores.__getitem__, reverse=True)
