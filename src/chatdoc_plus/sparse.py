"""Keyword vectors (BM25) for Qdrant, which applies the IDF part itself. No model to download."""

import re
import unicodedata
import zlib
from collections import Counter

from qdrant_client.models import SparseVector

_K1 = 1.2
_B = 0.75
_AVERAGE_LENGTH = 180  # words in a typical passage

_WORD = re.compile(r"\w+")
_STOPWORDS = frozenset(
    # English
    "a an and are as at be been but by can did do does for from had has have he her his how i if in "
    "into is it its me my no not of on or our she so than that the their them then there these they "
    "this to was we were what when where which who why will with would you your "
    # French
    "au aux avec ce ces cette comme dans de des du elle elles en est et etre eux il ils je la le les "
    "leur leurs lui ma mais mes moi mon ne nos notre nous on ont ou par pas pour qu que quel quelle "
    "quelles quels qui sa se ses son sont sur ta te tes toi ton tu un une vos votre vous y".split()
)


def tokenize(text: str) -> list[str]:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(c for c in decomposed if not unicodedata.combining(c))
    tokens = []
    for word in _WORD.findall(folded):
        if word in _STOPWORDS or (len(word) == 1 and not word.isdigit()):
            continue
        # Light plural folding, good enough for English and French.
        if len(word) > 3 and word[-1] in "sx" and word[-2] != "s" and word.isalpha():
            word = word[:-1]
        tokens.append(word)
    return tokens


def _vector(weights: dict[str, float]) -> SparseVector:
    # Two words that share a hash simply add up; collisions are rare on 32 bits.
    merged: dict[int, float] = {}
    for word, weight in weights.items():
        index = zlib.crc32(word.encode())
        merged[index] = merged.get(index, 0.0) + weight
    return SparseVector(indices=list(merged), values=list(merged.values()))


def document_vector(text: str) -> SparseVector:
    tokens = tokenize(text)
    norm = _K1 * (1 - _B + _B * len(tokens) / _AVERAGE_LENGTH)
    return _vector({w: n * (_K1 + 1) / (n + norm) for w, n in Counter(tokens).items()})


def query_vector(text: str) -> SparseVector:
    return _vector(dict.fromkeys(tokenize(text), 1.0))
