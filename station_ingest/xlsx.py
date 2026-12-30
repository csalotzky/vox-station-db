"""Read cells from a named XLSX worksheet."""

from base64 import b64decode
from io import BytesIO
import posixpath
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def worksheet_rows(source, name):
    if source.get("encoding") != "base64":
        raise ValueError(f"Expected an XLSX snapshot at {source['url']}")
    try:
        with ZipFile(BytesIO(b64decode(source["content"], validate=True))) as workbook:
            sheets = ElementTree.fromstring(workbook.read("xl/workbook.xml"))
            sheet = next(sheet for sheet in sheets.findall(".//s:sheet", NS) if sheet.get("name") == name)
            rels = ElementTree.fromstring(workbook.read("xl/_rels/workbook.xml.rels"))
            target = next(rel.attrib["Target"] for rel in rels if rel.get("Id") == sheet.get(RID))
            path = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
            grid = ElementTree.fromstring(workbook.read(path))
            shared = []
            if "xl/sharedStrings.xml" in workbook.namelist():
                strings = ElementTree.fromstring(workbook.read("xl/sharedStrings.xml"))
                shared = ["".join(node.text or "" for node in item.findall(".//s:t", NS)) for item in strings]
        rows = []
        for row in grid.findall("s:sheetData/s:row", NS):
            cells = {}
            for cell in row.findall("s:c", NS):
                column = cell.attrib["r"].rstrip("0123456789")
                value = cell.findtext("s:v", default="", namespaces=NS)
                if cell.get("t") == "s":
                    value = shared[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(node.text or "" for node in cell.findall("s:is//s:t", NS))
                cells[column] = value.strip()
            rows.append((row.attrib["r"], cells))
        return rows
    except (BadZipFile, ElementTree.ParseError, IndexError, KeyError, StopIteration) as error:
        raise ValueError(f"Could not read worksheet {name} at {source['url']}") from error
