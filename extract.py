
"""Text Extraction - Performance V3"""

import io
import os
import time
import logging

from threading import Lock
from docx import Document
import pypdfium2 as pdfium


logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024

PDF_LOCK = Lock()

PDF_FAST_MODE = os.environ.get(
    "PDF_FAST_MODE", "0"
) == "1"


# ==========================================
# PDF TEXT EXTRACTION
# ==========================================

def extract_pdf(stream):

    start = time.perf_counter()

    stream.seek(0)

    document = pdfium.PdfDocument(stream)

    try:

        page_count = len(document)

        with io.StringIO() as output:

            for i in range(page_count):

                page = document[i]

                try:

                    textpage = page.get_textpage()

                    try:

                        if PDF_FAST_MODE:

                            try:
                                text = textpage.get_text_range(
                                    force_this=True
                                )
                            except TypeError:
                                text = textpage.get_text_range()

                        else:

                            text = textpage.get_text_bounded()

                        if text:
                            output.write(text)

                        output.write("\n")

                    finally:

                        textpage.close()

                finally:

                    page.close()

            result = output.getvalue()

        elapsed = time.perf_counter() - start

        print(
            f"[PDF PERFORMANCE] "
            f"Pages: {page_count} | "
            f"Characters: {len(result)} | "
            f"Fast mode: {PDF_FAST_MODE} | "
            f"Time: {elapsed:.2f}s",
            flush=True
        )

        return result

    finally:

        document.close()


# ==========================================
# MAIN TEXT EXTRACTION
# ==========================================

def extract_text(file):

    if not file or not file.filename:
        return ""

    try:

        stream = file.stream

        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(0)

        if size > MAX_FILE_SIZE:

            logger.warning(
                "File exceeds 10 MB limit."
            )

            return ""

        name = file.filename.lower()

        # PDF DOCUMENT

        if name.endswith(".pdf"):

            with PDF_LOCK:

                return extract_pdf(stream)

        # WORD DOCUMENT

        if name.endswith(".docx"):

            document = Document(stream)

            return "\n".join(
                p.text for p in document.paragraphs
            )

        # TEXT DOCUMENT

        if name.endswith(".txt"):

            return stream.read().decode(
                "utf-8-sig",
                errors="replace"
            )

        return ""

    except Exception as error:

        logger.warning(
            "Text extraction failed: %s",
            type(error).__name__
        )

        return ""
