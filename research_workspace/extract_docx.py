from __future__ import annotations

import json
from pathlib import Path

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "abstract research.docx"
OUT = ROOT / "research_workspace" / "source_extract"


def cell_text(cell) -> str:
    return " ".join(p.text.strip() for p in cell.paragraphs if p.text.strip())


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    doc = Document(SOURCE)

    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    tables = []
    for table in doc.tables:
        rows = []
        for row in table.rows:
            rows.append([cell_text(cell) for cell in row.cells])
        tables.append(rows)

    text_lines = []
    md_lines = ["# Extracted Source Document", "", f"Source: `{SOURCE.name}`", ""]

    if paragraphs:
        md_lines.extend(["## Paragraphs", ""])
        for i, para in enumerate(paragraphs, 1):
            text_lines.append(para)
            md_lines.append(f"{i}. {para}")
        md_lines.append("")

    if tables:
        md_lines.extend(["## Tables", ""])
        for t_index, rows in enumerate(tables, 1):
            md_lines.append(f"### Table {t_index}")
            md_lines.append("")
            if rows:
                width = max(len(row) for row in rows)
                normalized = [row + [""] * (width - len(row)) for row in rows]
                header = normalized[0]
                md_lines.append("| " + " | ".join(header) + " |")
                md_lines.append("| " + " | ".join(["---"] * width) + " |")
                for row in normalized[1:]:
                    md_lines.append("| " + " | ".join(row) + " |")
            md_lines.append("")

    metadata = {
        "source_file": str(SOURCE),
        "paragraph_count": len(paragraphs),
        "table_count": len(tables),
        "tables": tables,
    }

    (OUT / "source_text.txt").write_text("\n\n".join(text_lines), encoding="utf-8")
    (OUT / "source_extracted.md").write_text("\n".join(md_lines), encoding="utf-8")
    (OUT / "source_metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
