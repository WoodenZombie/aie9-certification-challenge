from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

import fitz

CHAPTER_SIZE_MIN = 15.0
SECTION_SIZE_MIN = 10.8
BODY_SIZE_MIN = 10.0

DISCLAIMER_TEXT = (
    "Draft (2019-12-11) of “Mathematics for Machine Learning”. Feedback: "
    "https://mml-book.com."
)
COPYRIGHT_TEXT = (
    "This material will be published by Cambridge University Press as "
    "Mathematics for Machine Learning by Marc Peter Deisenroth, A. Aldo "
    "Faisal, and Cheng Soon Ong. This pre-publication version is free to "
    "view and download for personal use only. Not for re-distribution, "
    "re-sale or use in derivative works. © by M. P. Deisenroth, A. A. "
    "Faisal, and C. S. Ong, 2019. https://mml-book.com."
)


def parse_mml_by_font(
    pdf_path: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Parse the MML PDF into topic nodes and vector chunks.

    Args:
        pdf_path (str): Path to the MML PDF file.

    Returns:
        Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]: Graph nodes and chunks.
    """

    doc = fitz.open(pdf_path)
    knowledge_graph: List[Dict[str, Any]] = []
    vector_chunks: List[Dict[str, Any]] = []

    current_chapter: Optional[Dict[str, Any]] = None
    current_section: Optional[Dict[str, Any]] = None
    page_content = ""

    section_regex = re.compile(r"^(\d+\.\d+(?:\.\d+)?)\s*(.*)")

    pending_chapter_num: Optional[str] = None
    is_building_chapter_title = False
    is_building_section_title = False

    previous_section_id: Optional[str] = None
    pages_to_skip = {199}

    for page_num in range(16, len(doc)):
        if page_num in pages_to_skip:
            continue

        blocks = doc[page_num].get_text("dict")["blocks"]

        for block in blocks:
            if block["type"] != 0:
                continue

            for line in block["lines"]:
                valid_spans = [span for span in line["spans"] if span["text"].strip()]
                if not valid_spans:
                    continue

                # Pick the longest span to avoid oversized symbols driving font size.
                dominant_span = max(valid_spans, key=lambda span: len(span["text"].strip()))
                line_font_size = dominant_span["size"]

                line_text = " ".join(span["text"].strip() for span in valid_spans).strip()
                if not line_text:
                    continue

                if line_text.lower().startswith("part i"):
                    continue

                if line_font_size < BODY_SIZE_MIN:
                    continue

                if line_font_size >= CHAPTER_SIZE_MIN:
                    is_building_section_title = False

                    if line_text.isdigit():
                        pending_chapter_num = line_text
                        is_building_chapter_title = False
                    elif is_building_chapter_title and current_chapter:
                        current_chapter["name"] += f" {line_text}"
                    elif pending_chapter_num and len(line_text) > 1 and any(
                        char.isalpha() for char in line_text
                    ):
                        chapter_id = f"chap_{pending_chapter_num}"
                        current_chapter = {
                            "id": chapter_id,
                            "name": line_text,
                            "type": "Chapter",
                            "prerequisites": [],
                        }
                        knowledge_graph.append(current_chapter)
                        current_section = None
                        pending_chapter_num = None
                        is_building_chapter_title = True
                    else:
                        page_content += f"{line_text} "
                        is_building_chapter_title = False
                    continue

                if line_font_size >= SECTION_SIZE_MIN:
                    is_building_chapter_title = False

                    sec_match = section_regex.match(line_text)
                    if sec_match:
                        section_num = sec_match.group(1)
                        section_id = f"sec_{section_num.replace('.', '_')}"
                        current_section = {
                            "id": section_id,
                            "name": line_text,
                            "parent": current_chapter["id"] if current_chapter else None,
                            "type": "Section",
                            "prerequisites": [previous_section_id]
                            if previous_section_id
                            else [],
                        }
                        knowledge_graph.append(current_section)
                        is_building_section_title = True
                        previous_section_id = section_id
                        continue

                    if (
                        is_building_section_title
                        and current_section
                        and not re.search(r"[.,;]", line_text)
                    ):
                        current_section["name"] += f" {line_text}"
                        continue

                    page_content += f"{line_text} "
                    is_building_section_title = False
                else:
                    page_content += f"{line_text} "
                    is_building_chapter_title = False
                    is_building_section_title = False

        active_topic = current_section or current_chapter

        if active_topic and page_content.strip():
            if "exercises" in active_topic["name"].lower():
                # Avoid training on practice questions that lack full context.
                page_content = ""
                continue

            clean_content = page_content.strip()
            clean_content = clean_content.replace(DISCLAIMER_TEXT, "")
            clean_content = clean_content.replace(COPYRIGHT_TEXT, "")

            vector_chunks.append(
                {
                    "chunk_id": str(uuid.uuid4()),
                    "topic_id": active_topic["id"],
                    "section": active_topic["name"],
                    "content": clean_content.strip(),
                    "page": page_num + 1,
                }
            )
            page_content = ""

    return knowledge_graph, vector_chunks


def main() -> None:
    """Run the parser on the default MML PDF file.

    Args:
        None: Uses the default file path.

    Returns:
        None: Prints summary statistics to stdout.
    """

    pdf_path = "mml-book.pdf"
    kg_nodes, chunks = parse_mml_by_font(pdf_path)
    print(f"Success! Nodes extracted: {len(kg_nodes)}")
    print(f"Success! Text chunks created: {len(chunks)}")


if __name__ == "__main__":
    main()