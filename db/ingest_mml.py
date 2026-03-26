from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Tuple

ROOT_DIR = Path(__file__).resolve().parents[1]

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import get_db_client
from db.parcer import parse_mml_by_font


def _resolve_pdf_path(argv: list[str]) -> str:
    """Resolve the PDF path from CLI arguments or defaults.

    Args:
        argv (list[str]): Raw CLI arguments.

    Returns:
        str: Resolved PDF path.
    """

    if len(argv) > 1:
        return argv[1]
    return str(ROOT_DIR / "mml-book.pdf")


def _validate_pdf_path(pdf_path: str) -> None:
    """Validate that the provided PDF path exists.

    Args:
        pdf_path (str): Path to validate.

    Returns:
        None: Raises FileNotFoundError if missing.
    """

    if not Path(pdf_path).exists():
        raise FileNotFoundError(
            "Access Denied: PDF not found. Provide a valid file path, e.g. "
            "`python db/ingest_mml.py path/to/mml-book.pdf`."
        )


def ingest_pdf(pdf_path: str) -> Tuple[Any, Any]:
    """Parse the PDF and ingest nodes and chunks into Neo4j.

    Args:
        pdf_path (str): Path to the MML PDF file.

    Returns:
        Tuple[object, object]: Results from node and chunk ingestion.
    """

    kg_nodes, vector_chunks = parse_mml_by_font(pdf_path)
    db = get_db_client()
    db.create_vector_index()

    kg_result = db.seed_knowledge_graph(kg_nodes)
    chunk_result = db.ingest_content_chunks(vector_chunks)
    return kg_result, chunk_result


def main() -> None:
    """Run the ingestion pipeline from the command line.

    Args:
        None: Uses CLI arguments for configuration.

    Returns:
        None: Prints ingestion results to stdout.
    """

    pdf_path = _resolve_pdf_path(sys.argv)
    _validate_pdf_path(pdf_path)

    kg_result, chunk_result = ingest_pdf(pdf_path)

    print("KG:", kg_result)
    print("Chunks:", chunk_result)


if __name__ == "__main__":
    main()