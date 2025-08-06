import pdfplumber
import tempfile
from pypdf import PdfReader, PdfWriter



def rotate_pdf_90_degrees(pdf_path, page_number=0):
    reader = PdfReader(pdf_path)
    writer = PdfWriter()

    for i, page in enumerate(reader.pages):
        if i == page_number:
            page.rotate(90)
        writer.add_page(page)

    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    with open(temp_file.name, "wb") as f:
        writer.write(f)

    return temp_file.name


def extract_text_from_pdf(pdf_path, page_number=0, dpi=300):
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_number]
        width, height = page.width, page.height

        right_box = (width * 0.8, 0, width, height)
        bottom_box = (0, height * 0.8, width, height)

        text_combined = ""
        words_combined = []

        page_right = page.within_bbox(right_box)
        if page_right:
            text_right = page_right.extract_text() or ""
            raw_words_right = page_right.extract_words()
            words_right = [{
                'text': w['text'],
                'left': w['x0'],
                'top': w['top'],
                'width': w['x1'] - w['x0'],
                'height': w['bottom'] - w['top']
            } for w in raw_words_right]
            text_combined += text_right + "\n"
            words_combined += words_right

        page_bottom = page.within_bbox(bottom_box)
        if page_bottom:
            text_bottom = page_bottom.extract_text() or ""
            raw_words_bottom = page_bottom.extract_words()
            words_bottom = [{
                'text': w['text'],
                'left': w['x0'],
                'top': w['top'],
                'width': w['x1'] - w['x0'],
                'height': w['bottom'] - w['top']
            } for w in raw_words_bottom]
            text_combined += text_bottom
            words_combined += words_bottom

        if text_combined.strip():
            return text_combined.strip(), words_combined, 'pdfplumber'
        return None, [], 'pdfplumber'


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "/home/robince/rfq_ingestion/project_title_and_address_extraction/src/tmp/sample.pdf"
    text, words, source = extract_text_from_pdf(path)
    print("Text Extracted:", text[:500], "...\n")
    print("Words Extracted:", words[:5])