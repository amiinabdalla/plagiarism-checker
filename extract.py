
# QAYBTA 2: TEXT EXTRACTION - PERFORMANCE OPTIMIZED

import io
import logging

from docx import Document
from pypdf import PdfReader

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024
CHUNK_SIZE = 64 * 1024


def extract_pdf(stream):
    """Extract PDF text page by page."""

    reader = PdfReader(stream, strict=False)

    if reader.is_encrypted:
        if not reader.decrypt(""):
            return ""

    with io.StringIO() as output:

        for page in reader.pages:

            text = page.extract_text()

            if text:
                output.write(text)
                output.write("\n")

        return output.getvalue()


def extract_docx(stream):
    """Extract text from Word documents."""

    doc = Document(stream)

    with io.StringIO() as output:

        for paragraph in doc.paragraphs:

            if paragraph.text:
                output.write(paragraph.text)
                output.write("\n")

        return output.getvalue()


def extract_txt(stream):
    """Read TXT files in small chunks."""

    with io.TextIOWrapper(
        stream,
        encoding="utf-8-sig",
        errors="replace"
    ) as reader:

        with io.StringIO() as output:

            while True:

                chunk = reader.read(CHUNK_SIZE)

                if not chunk:
                    break

                output.write(chunk)

            return output.getvalue()


def extract_text(file):
    """Extract text from PDF, DOCX and TXT files."""

    if not file or not file.filename:
        return ""

    name = file.filename.lower()

    try:

        stream = file.stream

        # Check actual uploaded file size
        stream.seek(0, 2)
        file_size = stream.tell()
        stream.seek(0)

        if file_size > MAX_FILE_SIZE:
            logger.warning("File exceeds 10 MB limit.")
            return ""

        if name.endswith(".pdf"):
            return extract_pdf(stream)

        elif name.endswith(".docx"):
            return extract_docx(stream)

        elif name.endswith(".txt"):
            return extract_txt(stream)

        else:
            logger.warning("Unsupported file format.")
            return ""

    except Exception as error:

        logger.warning(
            "Text extraction failed: %s",
            type(error).__name__
        )

        return ""
