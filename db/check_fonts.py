from __future__ import annotations

from typing import Dict

import fitz


def inspect_font_sizes(pdf_path: str, page_index: int) -> None:
    """Inspect font sizes on a PDF page to tune parsing thresholds.

    Args:
        pdf_path (str): Path to the PDF file.
        page_index (int): Zero-based index of the page to analyze.

    Returns:
        None: Prints font size samples to stdout.
    """

    doc = fitz.open(pdf_path)
    page = doc[page_index]
    blocks = page.get_text("dict")["blocks"]

    font_samples: Dict[float, str] = {}

    for block in blocks:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                size = round(span["size"], 2)
                text = span["text"].strip()

                if not text:
                    continue
                if size not in font_samples:
                    font_samples[size] = text
                elif len(font_samples[size]) < 60:
                    font_samples[size] += f" {text}"

    print(f"--- Font Sizes found on physical page {page_index + 1} ---")

    for size in sorted(font_samples.keys(), reverse=True):
        print(f"{size:>6} pt  ->  \"{font_samples[size]}...\"")


def main() -> None:
    """Run the font inspection with a default sample page.

    Args:
        None: Uses default file and page settings.

    Returns:
        None: Prints results to stdout.
    """

    inspect_font_sizes("mml-book.pdf", 17)


if __name__ == "__main__":
    main()