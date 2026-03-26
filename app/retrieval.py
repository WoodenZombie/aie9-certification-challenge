from __future__ import annotations

from typing import Any, Dict, List, TypedDict

from .database import get_db_client


class FilteredContext(TypedDict):
    """Structured context response for retrieval calls.

    Args:
        None: TypedDict entries are defined by class attributes.

    Returns:
        None: TypedDict used for static type checking only.
    """

    resolved_topic_id: str
    chunks: List[Dict[str, Any]]


def get_filtered_context(
    resolved_topic_id: str,
    query_text: str,
    top_k: int = 5,
) -> FilteredContext:
    """Retrieve vector chunks based on a resolved topic.

    Args:
        resolved_topic_id (str): Topic identifier selected by the agent.
        query_text (str): Query used to retrieve relevant chunks.
        top_k (int): Maximum number of chunks to return.

    Returns:
        FilteredContext: Dictionary containing the topic id and chunks.
    """

    db = get_db_client()
    chunks = db.vector_search_by_topic(
        topic_id=resolved_topic_id,
        query_text=query_text,
        top_k=top_k,
    )

    return {
        "resolved_topic_id": resolved_topic_id,
        "chunks": chunks,
    }