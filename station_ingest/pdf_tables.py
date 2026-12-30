"""Extract cells from a full-width text table with drawn grid lines."""

from base64 import b64decode
from contextlib import closing


def read_pages(source):
    try:
        import pypdfium2 as pdfium
    except ModuleNotFoundError as error:
        raise ValueError("Install the PDF dependency with python -m pip install -r requirements-pdf.txt") from error
    if source.get("encoding") != "base64":
        raise ValueError(f"Expected a saved PDF from {source['url']}")
    try:
        with closing(pdfium.PdfDocument(b64decode(source["content"], validate=True))) as document:
            return [page.get_textpage().get_text_range() for page in document]
    except pdfium.PdfiumError as error:
        raise ValueError(f"Could not read PDF from {source['url']}: {error}") from error


def read_grid(source, *, expected_columns):
    try:
        import pypdfium2 as pdfium
    except ModuleNotFoundError as error:
        raise ValueError("Install the PDF dependency with python -m pip install -r requirements-pdf.txt") from error
    if source.get("encoding") != "base64":
        raise ValueError(f"Expected a saved PDF from {source['url']}")
    try:
        with closing(pdfium.PdfDocument(b64decode(source["content"], validate=True))) as document:
            if len(document) != 1:
                raise ValueError(f"Expected one PDF page from {source['url']}")
            page = document[0]
            width, height = page.get_size()
            paths = [obj.get_bounds() for obj in page.get_objects() if obj.type == pdfium.raw.FPDF_PAGEOBJ_PATH]
            xs = sorted({
                round((left + right) / 2, 3) for left, bottom, right, top in paths
                if top - bottom > height * 0.45 and right - left < 1
            })
            ys = sorted({
                round((bottom + top) / 2, 3) for left, bottom, right, top in paths
                if right - left > width * 0.65 and top - bottom < 1
            }, reverse=True)
            if len(xs) != expected_columns + 1 or len(ys) < 2:
                raise ValueError(f"Unexpected PDF grid at {source['url']}")
            text = page.get_textpage()
            grid = [[
                " ".join(text.get_text_bounded(left=left + .3, right=right - .3,
                                               bottom=bottom + .3, top=top - .3).split())
                for left, right in zip(xs, xs[1:])
            ] for top, bottom in zip(ys, ys[1:])]
            return grid, text.get_text_range()
    except pdfium.PdfiumError as error:
        raise ValueError(f"Could not read PDF from {source['url']}: {error}") from error
