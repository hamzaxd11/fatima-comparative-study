from __future__ import annotations

from pathlib import Path
import json
import re
import zipfile

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "abstract research.docx"
OUT = ROOT / "research_workspace" / "outputs"
META = ROOT / "research_workspace" / "metadata"

DOCX_FILES = [
    OUT / "abstract research - compared FINAL.docx",
    OUT / "abstract research - NATURAL ACADEMIC.docx",
    OUT / "abstract research - CONCISE JOURNAL.docx",
    OUT / "abstract research - PLAIN SCHOLARLY.docx",
]

MARKDOWN_FILES = [
    OUT / "comparative_discussion.md",
    OUT / "comparative_discussion_natural_academic.md",
    OUT / "comparative_discussion_concise_journal.md",
    OUT / "comparative_discussion_plain_scholarly.md",
]

STALE_PHRASES = [
    "very poor practice",
    "therefore appear better informed",
    "education can improve knowledge and willingness",
    "lower donation among female students may reflect",
    "knowledge in that study was lower",
]

EXPECTED_DOIS = [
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
]
EXPECTED_ORIGINAL_DOIS = ["10.7759/cureus.7733"]

EXPECTED_REFERENCE_DETAILS = [
    "2023;5(4):232-242",
    "2024;7(4):18-23",
    "2024;15(1):35-39",
    "2024;40(10):2261-2266",
    "2024;15:487-493",
    "2025;3(1):129-137",
    "2025;2(2):152-157",
    "2025;13(4):26-34",
    "2026;4(1):32-36",
    "2022:158-174",
    "2023;10(12):4814-4819",
    "2023;25(Suppl 1):S69-S73",
    "2024;14(1):8219",
]


def document_text(doc: Document) -> str:
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.extend(p.text for p in cell.paragraphs)
    return "\n".join(parts)


def table_text(table) -> list[list[str]]:
    return [[cell.text for cell in row.cells] for row in table.rows]


def external_hyperlinks(doc: Document) -> list[str]:
    return [rel.target_ref for rel in doc.part.rels.values() if rel.reltype.endswith("/hyperlink")]


def source_body_paragraphs() -> list[str]:
    paragraphs = [p.text for p in Document(SOURCE).paragraphs]
    reference_indexes = [i for i, text in enumerate(paragraphs) if text.strip().lower() == "references"]
    return paragraphs[: reference_indexes[-1]] if reference_indexes else paragraphs


def media_members(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist() if name.startswith("word/media/")}


def main() -> None:
    lines = ["# Final DOCX Integrity Report", ""]
    all_ok = True
    source_body = source_body_paragraphs()
    source_doc = Document(SOURCE)
    source_media = media_members(SOURCE)
    for path, markdown_path in zip(DOCX_FILES, MARKDOWN_FILES):
        exists = path.exists()
        lines.append(f"## {path.name}")
        lines.append("")
        lines.append(f"- Exists: {exists}")
        if not exists:
            all_ok = False
            lines.append("")
            continue
        doc = Document(path)
        text = document_text(doc)
        links = external_hyperlinks(doc)
        doi_links = [link.lower().rstrip("/") for link in links if "doi.org/" in link.lower()]
        actual_dois = [link.split("doi.org/", 1)[1] for link in doi_links]
        comparator_dois = [doi for doi in actual_dois if doi in EXPECTED_DOIS]
        headings = [(p.style.name, p.text.strip()) for p in doc.paragraphs if p.text.strip() and p.style.name.startswith("Heading")]
        heading_text = [text for _, text in headings]
        comparison_positions = [i for i, value in enumerate(heading_text) if "comparison" in value.lower() or "comparative" in value.lower()]
        references_positions = [i for i, value in enumerate(heading_text) if value == "References"]
        recent_positions = [i for i, value in enumerate(heading_text) if value == "Recent Comparator Study References"]
        generated_prefix = [p.text for p in doc.paragraphs[: len(source_body)]]
        expected_references = [f"{index}." for index in range(1, 14)]
        comparator_reference_paragraphs = [p.text.strip() for p in doc.paragraphs if re.match(r"^(?:[1-9]|1[0-3])\.\s", p.text.strip())]
        markdown = markdown_path.read_text(encoding="utf-8")
        cited_numbers = {
            int(number)
            for citation in re.findall(r"\[([^\]]+)\]", markdown)
            for number in re.findall(r"\d+", citation)
            if 1 <= int(number) <= 13
        }
        checks = {
            "Source body paragraphs preserved exactly": generated_prefix == source_body,
            "All source tables preserved exactly": len(doc.tables) >= len(source_doc.tables) and all(table_text(output) == table_text(source) for output, source in zip(doc.tables, source_doc.tables)),
            "Source media preserved byte-for-byte": media_members(path) == source_media,
            "Comparison heading precedes final references": bool(comparison_positions and references_positions and comparison_positions[0] < references_positions[-1]),
            "Comparator heading follows final references": bool(recent_positions and references_positions and recent_positions[-1] > references_positions[-1]),
            "Exactly 13 numbered comparator references": len(comparator_reference_paragraphs) == 13 and all(paragraph.startswith(prefix) for paragraph, prefix in zip(comparator_reference_paragraphs, expected_references)),
            "Expected journal details present in all references": len(comparator_reference_paragraphs) == 13 and all(detail in paragraph for detail, paragraph in zip(EXPECTED_REFERENCE_DETAILS, comparator_reference_paragraphs)),
            "Exact expected comparator DOI set linked once each": len(comparator_dois) == 13 and comparator_dois == EXPECTED_DOIS,
            "Original Javaeed reference DOI linked": all(actual_dois.count(doi) == 1 for doi in EXPECTED_ORIGINAL_DOIS),
            "Each expected reference is cited in comparison markdown": cited_numbers == set(range(1, 14)),
        }
        for label, ok in checks.items():
            lines.append(f"- {label}: {ok}")
            all_ok = all_ok and ok
        lines.append(f"- DOI hyperlinks: {len(doi_links)}")
        lines.append(f"- Other external hyperlinks: {len(links) - len(doi_links)}")
        lines.append("")

    lines.append("## Stale-Wording Check")
    lines.append("")
    for path in MARKDOWN_FILES:
        text = path.read_text(encoding="utf-8").lower()
        found = [phrase for phrase in STALE_PHRASES if phrase in text]
        missing_citations = [number for number in range(1, 14) if not re.search(rf"\[(?:[^\]]*\D)?{number}(?:\D[^\]]*)?\]", text)]
        ok = not found and not missing_citations
        all_ok = all_ok and ok
        details = []
        if found:
            details.append(f"stale: {', '.join(found)}")
        if missing_citations:
            details.append(f"missing citations: {missing_citations}")
        lines.append(f"- {path.name}: {ok}" + (f" | {'; '.join(details)}" if details else ""))

    lines.extend(["", f"Overall integrity status: {all_ok}"])
    META.mkdir(parents=True, exist_ok=True)
    (META / "final_docx_integrity_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
