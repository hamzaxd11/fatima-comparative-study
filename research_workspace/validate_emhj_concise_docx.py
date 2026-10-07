from __future__ import annotations

import re
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
MD = ROOT / "research_workspace" / "outputs" / "abstract research - CONCISE JOURNAL - EMHJ.md"
DOCX = ROOT / "research_workspace" / "outputs" / "abstract research - CONCISE JOURNAL - EMHJ.docx"
ORIGINAL = ROOT / "research_workspace" / "outputs" / "abstract research - CONCISE JOURNAL.docx"
EXPECTED_DOIS = {
    "10.7759/cureus.7733",
    "10.51127/jamdc5i4oa06",
    "10.54393/pbmj.v7i04.1068",
    "10.62118/jmmc.v15i1.465",
    "10.12669/pjms.40.10.8803",
    "10.2147/jbm.s446697",
    "10.71000/faq39r22",
    "10.62134/khatamuni.93",
    "10.52131/pjhss.2025.v13i4.2998",
    "10.37939/jnah.v4i01.178",
    "10.53808/kus.2022.icstem4ir.0056-se",
    "10.18203/2394-6040.ijcmph20233784",
    "10.4103/jmms.jmms_104_22",
    "10.1038/s41598-024-58284-4",
}


def section(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def citation_order(text: str) -> list[int]:
    order = []
    for group in re.findall(r"\*\(([\d,–-]+)\)\*", text):
        for item in group.split(","):
            if "–" in item or "-" in item:
                first, last = map(int, re.split(r"[–-]", item))
                values = range(first, last + 1)
            else:
                values = (int(item),)
            for value in values:
                if value not in order:
                    order.append(value)
    return order


def hyperlinks(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        rels = archive.read("word/_rels/document.xml.rels").decode("utf-8")
    return re.findall(r'Target="(https?://[^"]+)"', rels)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def paragraph_text(paragraph) -> str:
    return "".join(node.text or "" for node in paragraph._p.xpath(".//w:t")).strip()


def clean_markdown(text: str) -> str:
    return text.replace("**", "").replace("*", "").strip()


def markdown_tables(text: str) -> list[list[list[str]]]:
    lines = text.splitlines()
    tables = []
    index = 0
    while index < len(lines):
        if not lines[index].strip().startswith("|"):
            index += 1
            continue
        block = []
        while index < len(lines) and lines[index].strip().startswith("|"):
            cells = [clean_markdown(cell) for cell in lines[index].strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                block.append(cells)
            index += 1
        tables.append(block)
    return tables


def citation_order_plain(text: str) -> list[int]:
    order = []
    for group in re.findall(r"\(([\d,–-]+)\)", text):
        for item in group.split(","):
            if "–" in item or "-" in item:
                first, last = map(int, re.split(r"[–-]", item))
                values = range(first, last + 1)
            else:
                values = (int(item),)
            for value in values:
                if value not in order:
                    order.append(value)
    return order


def main() -> None:
    check(ORIGINAL.exists(), "Original concise DOCX must remain available")
    concise_references = [int(match.group(1)) for paragraph in Document(ORIGINAL).paragraphs for match in [re.match(r"^(\d+)\. ", paragraph.text)] if match]
    check(concise_references == list(range(1, 18)), "Comparison-focused concise DOCX references must run from 1 to 17")
    check(MD.exists() and DOCX.exists(), "EMHJ files are missing")
    text = MD.read_text(encoding="utf-8")
    document = Document(DOCX)
    paragraphs = [paragraph_text(paragraph) for paragraph in document.paragraphs if paragraph_text(paragraph)]
    headings = [paragraph_text(paragraph) for paragraph in document.paragraphs if paragraph.style.name.startswith("Heading")]
    title = text.splitlines()[0].removeprefix("# ")
    abstract = section(text, "## Abstract", "## Background")
    main_text = section(text, "## Background", "## Declarations")
    references = re.findall(r"^(?:[1-9]|1[0-5])\. ", text, re.MULTILINE)
    urls = hyperlinks(DOCX)
    dois = {url.lower().split("doi.org/", 1)[1].rstrip(".") for url in urls if "doi.org/" in url.lower()}

    check(len(title.split()) <= 15, "Title exceeds 15 words")
    check(all(label in abstract for label in ("**Background:**", "**Aim:**", "**Methods:**", "**Results:**", "**Conclusion:**")), "Structured abstract label missing")
    check(len(abstract.split()) <= 250, "Abstract exceeds 250 words")
    check(len(main_text.split()) <= 3000, "Main text exceeds 3000 words")
    check(len(references) == 15, "Expected 15 Markdown references")
    check(citation_order(text) == list(range(1, 16)), "Markdown citations are not sequential")
    check(not re.search(r"\[\d+(?:[-,]\d+)*\]", text), "Square-bracket citation found")
    check(len(document.tables) == 3 and len(document.inline_shapes) == 0, "Expected 3 tables and no figures")

    expected_headings = [match.group(2).strip() for match in re.finditer(r"^(#{2,4})\s+(.*)$", text, re.MULTILINE)]
    check(headings == expected_headings, "DOCX headings do not exactly match Markdown headings")
    check(len(headings) == len(set(headings)), "Duplicate Word heading found")
    check("Comparison with recent studies" in headings, "Comparison with recent studies subsection is missing")
    check(headings.index("Discussion") < headings.index("Comparison with recent studies") < headings.index("Study limitations"), "Comparison subsection is not in the expected Discussion position")
    check(headings.count("References") == 1, "Expected one References heading")
    check("Original Source References" not in headings and "Recent Comparator Study References" not in headings, "Redundant reference subheading found")
    check("Table of Contents" not in paragraphs and "Annexure" not in " ".join(paragraphs), "Non-journal material found")
    check("Dr. Iram Arshad; Muhammad Hamza Adnan" in " ".join(paragraphs), "Muhammad Hamza Adnan is not after Dr. Iram Arshad")
    check(dois == EXPECTED_DOIS, "DOCX DOI set mismatch")
    check(all(sum(doi in url.lower() for url in urls) == 1 for doi in EXPECTED_DOIS), "A DOI hyperlink is missing or duplicated")

    docx_text = "\n".join(paragraphs)
    check(citation_order_plain(docx_text) == list(range(1, 16)), "DOCX citations are not sequential")
    check(len(re.findall(r"^(?:[1-9]|1[0-5])\. ", docx_text, re.MULTILINE)) == 15, "DOCX reference list is incomplete")
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped == "---" or stripped.startswith("|") or re.fullmatch(r":?-{3,}:?", stripped):
            continue
        expected = clean_markdown(re.sub(r"^#{1,4}\s+", "", stripped))
        check(expected in paragraphs, f"DOCX is missing Markdown content: {expected[:80]}")

    expected_tables = markdown_tables(text)
    actual_tables = [
        [[paragraph_text(cell.paragraphs[0]) for cell in row.cells] for row in table.rows]
        for table in document.tables
    ]
    check(actual_tables == expected_tables, "DOCX table contents do not match Markdown")

    normal = document.styles["Normal"]
    check(normal.font.name == "Times New Roman" and normal.font.size.pt == 12, "Normal font is not Times New Roman 12 point")
    check(normal.paragraph_format.line_spacing == 2, "Normal style is not double-spaced")
    section0 = document.sections[0]
    check(round(section0.page_width.mm) == 210 and round(section0.page_height.mm) == 297, "Page size is not A4")
    check(all(abs(value.inches - 1) < 0.01 for value in (section0.top_margin, section0.bottom_margin, section0.left_margin, section0.right_margin)), "Margins are not one inch")
    columns = section0._sectPr.xpath("./w:cols")
    check(not columns or columns[0].get(qn("w:num")) in (None, "1"), "Document is not single-column")
    check(all(paragraph.paragraph_format.line_spacing == 2 for table in document.tables for row in table.rows for cell in row.cells for paragraph in cell.paragraphs), "Table text is not double-spaced")

    citation_runs = [
        run
        for paragraph in document.paragraphs
        for run in paragraph.runs
        if re.fullmatch(r"\([\d,–-]+\)", run.text)
    ]
    check(bool(citation_runs) and all(run.italic for run in citation_runs), "DOCX citations are not italic")

    with zipfile.ZipFile(DOCX) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    check(xml.count('w:type="page"') == 1, "Only the title-page break should be explicit")
    check(xml.count("w:pageBreakBefore") == 1, "Only References should use page-break-before")

    print(f"EMHJ_VALID: {len(abstract.split())}-word abstract; {len(main_text.split())}-word main text; 15 references; 3 tables; 0 figures")


if __name__ == "__main__":
    main()
