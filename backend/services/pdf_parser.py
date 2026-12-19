from pypdf import PdfReader
from io import BytesIO


def extract_text_from_pdf(content: bytes):
    pdf = PdfReader(BytesIO(content))

    text = ""

    for page in pdf.pages:
        text += (page.extract_text() or "") + "\n"

    return text.strip()