import json
import numpy as np
from app.db.db import database

DEFAULT_SIMILARITY_THRESHOLD = 0.85


def _to_float32_array(embedding) -> np.ndarray:
    arr = np.asarray(embedding, dtype=np.float32)
    return arr.ravel()


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Compute cosine similarity between two 1D vectors."""
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return float(np.dot(vec_a, vec_b) / (norm_a * norm_b))


def lookup(
    document_id: str,
    question_embedding,
    threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
):
    """Return the best cached answer for document_id if similarity >= threshold."""
    entries = database.get_semantic_cache_entries(document_id)
    if not entries:
        return None

    query_vec = _to_float32_array(question_embedding)
    best_match = None
    best_score = -1.0

    for row in entries:
        cached_vec = np.frombuffer(row["embedding"], dtype=np.float32)
        if cached_vec.shape != query_vec.shape:
            continue
        score = cosine_similarity(query_vec, cached_vec)
        if score >= threshold and score > best_score:
            best_score = score
            sources = json.loads(row["sources"]) if row["sources"] else []
            best_match = {
                "answer": row["answer"],
                "sources": sources,
                "characters": row["characters"] or 0,
                "similarity": score,
            }

    return best_match


def store(
    document_id: str,
    question: str,
    question_embedding,
    answer: str,
    sources=None,
    characters: int = 0,
):
    """Store a question embedding and its answer/citations in the semantic cache."""
    vec = _to_float32_array(question_embedding)
    database.store_semantic_cache(
        document_id=document_id,
        question=question,
        embedding_bytes=vec.tobytes(),
        answer=answer,
        sources=sources,
        characters=characters,
    )
