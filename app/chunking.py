"""Chunking. TODO 1.

One decision, two numbers, and they trade against each other. Smaller chunks
raise the chance that a retrieved passage is entirely on topic and lower the
chance that the whole answer is inside one of them. Larger chunks do the
reverse.

The thing that makes the trade measurable is that every chunk keeps its
doc_id and its section. The gold set names sections, the scorer resolves
sections to chunk ids at scoring time, and so the same gold set scores any
size you try. If chunks lost their section, changing the chunker would
invalidate the gold set and the sweep in block 3 would be impossible.
"""

from __future__ import annotations

from dataclasses import dataclass

from .corpus_loader import Section, load_sections


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    section: str
    text: str

    @property
    def key(self) -> tuple[str, str]:
        return (self.doc_id, self.section)


def chunk_sections(sections: list[Section], size: int = 600,
                   overlap: int = 80) -> list[Chunk]:
    """Split each section into chunks, keeping its identity.

    Return a list of Chunk. Every chunk carries the doc_id and the section
    it came from, because the gold set names sections and the scorer
    resolves them at scoring time. Lose that and the chunk sweep in block 3
    becomes impossible.
    """
    stride = size - overlap
    if stride <= 0:
        raise ValueError(f"size ({size}) must be strictly greater than overlap ({overlap})")

    chunks: list[Chunk] = []

    for sec in sections:
        text = sec.text
        if not text:
            continue

        # Finestra scorrevole sul testo della sezione
        idx = 0
        for start in range(0, len(text), stride):
            piece = text[start : start + size]
            chunk_text = f"{sec.section}\n{piece}"
            chunk_id = f"{sec.doc_id}:{sec.section}:{idx}"

            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_id=sec.doc_id,
                    section=sec.section,
                    text=chunk_text,
                )
            )
            idx += 1

            # Se il chunk attuale ha già raggiunto la fine del testo, non proseguire
            if start + size >= len(text):
                break

    return chunks


def load_chunks(size: int = 600, overlap: int = 80) -> list[Chunk]:
    return chunk_sections(load_sections(), size=size, overlap=overlap)
