"""Text extraction with PDFium and explicit resource cleanup."""
import io
import logging
from threading import Lock
from docx import Document
import pypdfium2 as pdfium

logger = logging.getLogger(__name__)
MAX_FILE_SIZE = 10 * 1024 * 1024
PDF_LOCK = Lock()


def extract_pdf(stream):
    # PDFium native resources must be released page by page.
    document = pdfium.PdfDocument(stream.read())
    try:
        with io.StringIO() as output:
            for i in range(len(document)):
                page = document[i]
                try:
                    textpage = page.get_textpage()
                    try:
                        output.write(textpage.get_text_bounded())
                        output.write('\n')
                    finally:
                        textpage.close()
                finally:
                    page.close()
            return output.getvalue()
    finally:
        document.close()


def extract_text(file):
    if not file or not file.filename:
        return ''
    try:
        stream = file.stream
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(0)
        if size > MAX_FILE_SIZE:
            return ''
        name = file.filename.lower()
        if name.endswith('.pdf'):
            with PDF_LOCK:
                return extract_pdf(stream)
        if name.endswith('.docx'):
            return '\n'.join(p.text for p in Document(stream).paragraphs)
        if name.endswith('.txt'):
            return stream.read().decode('utf-8-sig', errors='replace')
        return ''
    except Exception as error:
        logger.warning('Text extraction failed: %s', type(error).__name__)
        return ''
