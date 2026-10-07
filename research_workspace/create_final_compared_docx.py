from __future__ import annotations

from pathlib import Path
import re
import argparse

from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "abstract research.docx"
COMPARISON = ROOT / "research_workspace" / "outputs" / "comparative_discussion - REFERENCES CORRECTED.md"
OUT = ROOT / "research_workspace" / "outputs" / "abstract research - compared FINAL.docx"

ORIGINAL_REFERENCES = [
    "World Health Organization. Global status report on blood safety and availability 2021. World Health Organization; 2022 Jun 30.",
    "Javaeed A, Kousar R, Farooq A, Hina S, Ghauri SK, Tabbasum T. Knowledge, attitude, and practice of blood donation among undergraduate medical students in Azad Kashmir. Cureus. 2020;12(4):e7733. https://doi.org/10.7759/cureus.7733",
    "The Nation. WHO and Pakistan call for 5M voluntary blood donations each year to save lives. Published June 14, 2025. Available at: https://www.nation.com.pk/14-Jun-2025/who-and-pakistan-call-for-5m-voluntary-blood-donations-each-year-to-save-lives",
    "World Health Organization. Blood Donor Selection: Guidelines on Assessing Donor Suitability for Blood Donation. Geneva: World Health Organization; 2012. PMID: 23700651.",
]


def delete_paragraph(paragraph) -> None:
    element = paragraph._element
    element.getparent().remove(element)
    paragraph._p = paragraph._element = None


def remove_original_reference_section(doc: Document) -> None:
    paragraphs = list(doc.paragraphs)
    start = None
    for index, paragraph in enumerate(paragraphs):
        if paragraph.text.strip().lower() == "references":
            start = index
    if start is None:
        return
    for paragraph in paragraphs[start:]:
        delete_paragraph(paragraph)


def clean_inline(text: str) -> str:
    return text.replace("**", "").replace("*", "")


def add_hyperlink(paragraph, text: str, url: str) -> None:
    part = paragraph.part
    relationship_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)

    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    properties.append(color)
    properties.append(underline)
    run.append(properties)

    text_node = OxmlElement("w:t")
    text_node.text = text
    run.append(text_node)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_paragraph_with_links(doc: Document, text: str):
    paragraph = doc.add_paragraph()
    pattern = re.compile(r"https?://[^\s)]+")
    cursor = 0
    for match in pattern.finditer(text):
        if match.start() > cursor:
            paragraph.add_run(text[cursor : match.start()])
        url = match.group(0).rstrip(".,;")
        trailing = match.group(0)[len(url) :]
        add_hyperlink(paragraph, url, url)
        if trailing:
            paragraph.add_run(trailing)
        cursor = match.end()
    if cursor < len(text):
        paragraph.add_run(text[cursor:])
    return paragraph


def split_table_row(line: str) -> list[str]:
    return [clean_inline(cell.strip()) for cell in line.strip().strip("|").split("|")]


def add_markdown_table(doc: Document, rows: list[str]) -> None:
    parsed = [split_table_row(row) for row in rows]
    if len(parsed) < 2:
        return
    header = parsed[0]
    body = parsed[2:]
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    for index, text in enumerate(header):
        table.rows[0].cells[index].text = text
    for row in body:
        cells = table.add_row().cells
        for index, text in enumerate(row[: len(header)]):
            cells[index].text = text


def add_markdown_without_references(doc: Document, markdown: str) -> None:
    lines = markdown.splitlines()
    ref_index = next((i for i, line in enumerate(lines) if line.strip().lower() == "## references"), len(lines))
    lines = lines[:ref_index]
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        if not line:
            index += 1
            continue
        if line.startswith("| "):
            table_lines = []
            while index < len(lines) and lines[index].startswith("| "):
                table_lines.append(lines[index])
                index += 1
            add_markdown_table(doc, table_lines)
            continue
        if line.startswith("# "):
            doc.add_heading(clean_inline(line[2:].strip()), level=1)
        elif line.startswith("## "):
            doc.add_heading(clean_inline(line[3:].strip()), level=2)
        elif line.startswith("### "):
            doc.add_heading(clean_inline(line[4:].strip()), level=3)
        else:
            add_paragraph_with_links(doc, clean_inline(line))
        index += 1


def get_recent_references(markdown: str) -> list[str]:
    lines = markdown.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().lower() == "## references"), None)
    if start is None:
        return []
    refs = []
    buffer = []
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if not stripped:
            if buffer:
                refs.append(clean_inline(" ".join(buffer)))
                buffer = []
            continue
        buffer.append(stripped)
    if buffer:
        refs.append(clean_inline(" ".join(buffer)))
    return refs


def add_final_references(doc: Document, markdown: str, fallback_markdown: str = "") -> None:
    doc.add_heading("References", level=1)
    for number, reference in enumerate(ORIGINAL_REFERENCES, 1):
        add_paragraph_with_links(doc, f"{number}. {reference}")
    references = get_recent_references(markdown) or get_recent_references(fallback_markdown)
    if [int(re.match(r"^(\d+)\. ", ref).group(1)) for ref in references] != list(range(5, 18)):
        raise ValueError("Comparison references must be numbered 5–17 in first-use order")
    for reference in references:
        add_paragraph_with_links(doc, reference)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--comparison", type=Path, default=COMPARISON)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()

    comparison_path = args.comparison if args.comparison.is_absolute() else ROOT / args.comparison
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    markdown = comparison_path.read_text(encoding="utf-8")
    fallback_markdown = COMPARISON.read_text(encoding="utf-8")
    doc = Document(SOURCE)
    remove_original_reference_section(doc)
    # The source calls an unidentified study the "parent article". Its 61.67%
    # male figure does not match the cited Javaeed study; use the supported
    # gender comparison from the first Lahore comparator instead.
    for paragraph in doc.paragraphs:
        if "parent article where males predominated" in paragraph.text:
            for run in paragraph.runs:
                run.text = run.text.replace(
                    "This mirrors findings in the parent article where males predominated (61.67%) and had higher donation rates",
                    "This is consistent with the gender association reported among Lahore medical students [5]",
                )
        if "parent article's call" in paragraph.text:
            for run in paragraph.runs:
                run.text = run.text.replace(
                    "align with the parent article's call for targeted programs",
                    "align with the call for targeted programs [5]",
                )
        if "While comparing the perception of donation interval their 45%" in paragraph.text:
            paragraph.runs[0].text = (
                "Among medical students in Lahore, 28.1% had donated despite 80% reporting "
                "a positive attitude [5]. In our sample, 32% reported previous donation. "
                "Fear of needles and health concerns may contribute to the gap between "
                "supportive attitudes and donation, but their effects were not tested here."
            )
            for run in paragraph.runs[1:]:
                run.text = ""
    paragraph = doc.add_paragraph()
    paragraph.add_run().add_break(WD_BREAK.PAGE)
    add_markdown_without_references(doc, markdown)
    add_final_references(doc, markdown, fallback_markdown)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)


if __name__ == "__main__":
    main()
