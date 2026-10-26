from app.ai.retrieval.chunking import MAX_CHUNK_CHARS, chunk_text


def test_short_text_is_one_chunk() -> None:
    assert chunk_text("We open at 9.\n\nWe close at 5.") == ["We open at 9.\n\nWe close at 5."]


def test_empty_text_has_no_chunks() -> None:
    assert chunk_text("  \n\n  ") == []


def test_long_text_is_split_within_the_limit_and_nothing_is_lost() -> None:
    paragraphs = [f"Paragraph {i}. " + "word " * 60 for i in range(12)]
    chunks = chunk_text("\n\n".join(paragraphs))
    assert len(chunks) > 1
    assert all(len(c) <= MAX_CHUNK_CHARS for c in chunks)
    joined = "\n".join(chunks)
    assert all(f"Paragraph {i}." in joined for i in range(12))


def test_one_huge_paragraph_is_cut_on_sentences_and_length() -> None:
    sentences = " ".join(f"Sentence number {i} is here." for i in range(200))
    chunks = chunk_text(sentences)
    assert len(chunks) > 1 and all(len(c) <= MAX_CHUNK_CHARS for c in chunks)
    unbroken = chunk_text("x" * 3000)
    assert len(unbroken) >= 4 and all(len(c) <= MAX_CHUNK_CHARS for c in unbroken)
