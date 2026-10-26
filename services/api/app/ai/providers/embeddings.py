import hashlib
import math
import re

# The pgvector column is fixed at this size. A real embedding adapter must produce the same
# dimension (or the column must be migrated).
EMBEDDING_DIMENSIONS = 256

_STOP = frozenset(
    "a an and are as at be but by can do does for from has have how i if in is it its me my of on "
    "or our so that the their there they this to us was we what when where which who will with you "
    "your".split()
)


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if w in _STOP:
            continue
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]  # crude plural folding: "haircuts" ~ "haircut"
        out.append(w)
    return out


class HashingEmbeddings:
    """Deterministic bag-of-words embeddings. Lexical only (no semantics), needs no credentials.

    Good enough for local development and tests; swap in a real embedding adapter for production.
    """

    dimensions = EMBEDDING_DIMENSIONS

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * self.dimensions
        for token in _tokens(text):
            digest = hashlib.sha256(token.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[index] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec] if norm else vec
