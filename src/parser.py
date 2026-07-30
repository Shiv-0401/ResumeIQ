"""
parser.py

Handles turning an uploaded resume file into plain text. Supports PDF
(via PyMuPDF / fitz) and plain-text (.txt) files.
"""

import fitz  # PyMuPDF


class UnsupportedFileTypeError(Exception):
    """Raised when the uploaded resume file isn't a supported type."""


def parse_pdf(file_stream):
    """
    Extract text from a PDF file-like object using PyMuPDF.

    Args:
        file_stream: a file-like object (e.g. Flask's FileStorage.stream)
                     containing PDF bytes.

    Returns:
        The concatenated text of all pages.
    """
    file_bytes = file_stream.read()
    text_parts = []

    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            text_parts.append(page.get_text())

    return "\n".join(text_parts)


def parse_txt(file_stream):
    """Decode a plain-text file-like object into a string."""
    raw = file_stream.read()
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="ignore")
    return raw


def parse_resume(file_storage):
    """
    Dispatch to the correct parser based on the uploaded file's extension.

    Args:
        file_storage: a Werkzeug FileStorage object from a Flask request
                       (has .filename and .stream/.read()).

    Returns:
        Extracted plain text of the resume.

    Raises:
        UnsupportedFileTypeError: if the file isn't a .pdf or .txt.
    """
    filename = (file_storage.filename or "").lower()

    if filename.endswith(".pdf"):
        return parse_pdf(file_storage.stream)
    elif filename.endswith(".txt"):
        return parse_txt(file_storage.stream)
    else:
        raise UnsupportedFileTypeError(
            f"Unsupported file type for '{file_storage.filename}'. "
            "Please upload a .pdf or .txt file."
        )
