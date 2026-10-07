"""Check citation identity, first-use ordering and document preservation."""

from pathlib import Path
import re
import zipfile

from docx import Document

from finalize_citations import INPUTS, OUTPUTS, citation_numbers
from create_final_compared_docx import ORIGINAL_REFERENCES, SOURCE


DOCX_NAMES = (
    "abstract research - compared FINAL.docx",
    "abstract research - NATURAL ACADEMIC.docx",
    "abstract research - CONCISE JOURNAL.docx",
    "abstract research - PLAIN SCHOLARLY.docx",
)


def paragraphs_before_references(doc):
    paragraphs = list(doc.paragraphs)
    start = next(i for i, p in enumerate(paragraphs) if p.text.strip() == "References")
    return paragraphs[:start]


def main() -> None:
    source = Document(SOURCE)
    original_body = paragraphs_before_references(source)
    source_tables = [[[cell.text for cell in row.cells] for row in table.rows] for table in source.tables]
    with zipfile.ZipFile(SOURCE) as archive:
        media = {n: archive.read(n) for n in archive.namelist() if n.startswith("word/media/")}

    for markdown_name, docx_name in zip(INPUTS, DOCX_NAMES):
        markdown = (OUTPUTS / markdown_name.replace(".md", " - REFERENCES CORRECTED.md")).read_text(encoding="utf-8")
        body, reference_section = markdown.split("## References\n", 1)
        references = re.findall(r"^(\d+)\. (.+)$", reference_section, re.MULTILINE)
        assert [int(n) for n, _ in references] == list(range(5, 18))
        first_use = []
        for group in re.findall(r"\[([\d,–-]+)\]", body):
            for number in citation_numbers(group):
                assert 5 <= number <= 17
                if number not in first_use:
                    first_use.append(number)
        assert first_use == list(range(5, 18)), (docx_name, first_use)

        docx_path = OUTPUTS / docx_name
        doc = Document(docx_path)
        text = "\n".join(p.text for p in doc.paragraphs)
        assert "parent article" not in text.lower()
        assert "61.67%" not in text and "their 45%" not in text
        ref_paragraphs = [p.text for p in doc.paragraphs if re.match(r"^\d+\. ", p.text)]
        assert [int(p.split(".", 1)[0]) for p in ref_paragraphs] == list(range(1, 18))
        assert all(original in p for original, p in zip(ORIGINAL_REFERENCES, ref_paragraphs))
        assert all(re.sub(r"\*", "", entry) in p for (_, entry), p in zip(references, ref_paragraphs[4:]))
        assert sum(p.text.strip() == "References" for p in doc.paragraphs) == 1
        assert not any(p.text.strip() in ("Original Source References", "Recent Comparator Study References") for p in doc.paragraphs)
        comparison_text = "\n".join(p.text for p in doc.paragraphs[len(original_body):]).split("\nReferences\n", 1)[0]
        comparison_text += "\n" + "\n".join(cell.text for table in doc.tables[len(source_tables):] for row in table.rows for cell in row.cells)
        cited_in_docx = {number for group in re.findall(r"\[([\d,–-]+)\]", comparison_text) for number in citation_numbers(group)}
        assert cited_in_docx == set(range(5, 18)), (docx_name, cited_in_docx)

        prefix = doc.paragraphs[:len(original_body)]
        assert len(prefix) == len(original_body)
        changed = {i for i, (old, new) in enumerate(zip(original_body, prefix)) if old.text != new.text}
        assert changed == {i for i, p in enumerate(original_body) if "parent article" in p.text.lower() or "While comparing the perception of donation interval" in p.text}, changed
        assert [[[cell.text for cell in row.cells] for row in table.rows] for table in doc.tables[:len(source_tables)]] == source_tables
        with zipfile.ZipFile(docx_path) as archive:
            assert {n: archive.read(n) for n in archive.namelist() if n.startswith("word/media/")} == media
        links = [r.target_ref for r in doc.part.rels.values() if r.reltype.endswith("/hyperlink")]
        assert len([link for link in links if "doi.org/" in link]) == 14
        for _, entry in references:
            doi = re.search(r"https://doi.org/[^\s]+", entry).group(0)
            assert sum(link == doi for link in links) == 1, doi
        print(f"PASS: {docx_name}: 17 references, ordered citations, 14 DOI links, source tables/media preserved")


if __name__ == "__main__":
    main()
