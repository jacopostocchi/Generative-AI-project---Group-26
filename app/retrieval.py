"""The index and the two retrievers. TODO 3.

Chroma is a black box here, exactly as the syllabus asks. You put vectors in
with metadata and you get ranked ids out. What is worth your attention is
what you put in and how you score what comes back.

Two retrievers, because block 2 compares them:

  dense     embeddings, cosine similarity. Good at meaning, indifferent to
            exact strings.
  keyword   term overlap. The reverse. Deliberately crude, so it is obvious
            what it is doing.
"""

from __future__ import annotations

import json
import re
import urllib.request

import chromadb
from .chunking import Chunk

from project.models import EMBED, OLLAMA_URL

EMBED_MODEL = EMBED.name


def embed(texts: list[str], batch: int = 32) -> list[list[float]]:
    """TODO 3a. Embed a list of texts, in batches.

    One call per chunk is the obvious version and it is roughly thirty times
    slower on this corpus. The endpoint takes a list, so give it one.

    POST to f"{OLLAMA_URL}/api/embed" with a JSON body of
    {"model": EMBED_MODEL, "input": [...]} and read the "embeddings" key.
    """
    if not texts:
        return []

    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), batch):
        batch_slice = texts[i : i + batch]
        payload = json.dumps({"model": EMBED_MODEL, "input": batch_slice}).encode("utf-8")
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/embed",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode("utf-8"))
            all_embeddings.extend(data["embeddings"])

    return all_embeddings


class DenseIndex:
    """TODO 3b. Build once per configuration, then query it."""

    def __init__(self, chunks: list[Chunk], name: str = "run_a"):
        """Build the index."""
        self.chunks_by_id: dict[str, Chunk] = {c.chunk_id: c for c in chunks}
        self.client = chromadb.EphemeralClient()
        self.collection = self.client.get_or_create_collection(name=name)

        if chunks:
            texts = [c.text for c in chunks]
            embeddings = embed(texts)
            self.dim: int = len(embeddings[0]) if embeddings else 0
            self.collection.add(
                ids=[c.chunk_id for c in chunks],
                documents=texts,
                embeddings=embeddings,
                metadatas=[{"doc_id": c.doc_id, "section": c.section} for c in chunks],
            )
        else:
            self.dim = 0

    def search(self, query: str, k: int = 20) -> list[Chunk]:
        """Embed the query, ask the collection, map ids back to Chunks."""
        if not self.chunks_by_id:
            return []

        query_vectors = embed([query])
        target_k = min(k, len(self.chunks_by_id))
        results = self.collection.query(
            query_embeddings=query_vectors,
            n_results=target_k,
        )

        matched_ids = results["ids"][0] if results.get("ids") else []
        return [self.chunks_by_id[cid] for cid in matched_ids if cid in self.chunks_by_id]


def keyword_search(chunks: list[Chunk], query: str,
                   k: int = 20) -> list[Chunk]:
    """TODO 3c. Term overlap. No model, no cost.

    Score each chunk by how many query terms appear in it, return the top k.
    Crude on purpose: in block 2 you will see a document that repeats a term
    in the wrong section outrank the section that answers the question.

    Break ties deterministically, by chunk_id, or two runs of your own code
    will disagree and you will spend ten minutes blaming the embedder.
    """
    query_terms = set(re.findall(r"\w+", query.lower()))
    if not query_terms:
        return sorted(chunks, key=lambda c: c.chunk_id)[:k]

    def score_chunk(c: Chunk) -> int:
        words = re.findall(r"\w+", c.text.lower())
        return sum(1 for w in words if w in query_terms)

    # Ordinamento per punteggio decrescente (-score) e chunk_id crescente per tie-breaking
    scored_chunks = sorted(chunks, key=lambda c: (-score_chunk(c), c.chunk_id))
    return scored_chunks[:k]
