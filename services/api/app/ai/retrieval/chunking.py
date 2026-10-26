import re

MAX_CHUNK_CHARS = 800
OVERLAP_CHARS = 100


def chunk_text(text: str) -> list[str]:
    """Split on paragraphs, pack them up to MAX_CHUNK_CHARS, and carry a small overlap between
    chunks so an answer split across a boundary is still found."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    pieces: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= MAX_CHUNK_CHARS:
            pieces.append(paragraph)
            continue
        # A very long paragraph: cut on sentence boundaries, then on raw length.
        current = ""
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            while len(sentence) > MAX_CHUNK_CHARS:
                if current:
                    pieces.append(current)
                    current = ""
                pieces.append(sentence[:MAX_CHUNK_CHARS])
                sentence = sentence[MAX_CHUNK_CHARS - OVERLAP_CHARS :]
            if current and len(current) + 1 + len(sentence) > MAX_CHUNK_CHARS:
                pieces.append(current)
                current = ""
            current = f"{current} {sentence}".strip()
        if current:
            pieces.append(current)

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if current and len(current) + 2 + len(piece) > MAX_CHUNK_CHARS:
            chunks.append(current)
            tail = current[-OVERLAP_CHARS:]
            current = (
                f"{tail}\n\n{piece}" if len(tail) + len(piece) + 2 <= MAX_CHUNK_CHARS else piece
            )
        else:
            current = f"{current}\n\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks
