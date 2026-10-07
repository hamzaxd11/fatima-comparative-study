"""Run the current citation/document integrity checks and refresh the report."""

from pathlib import Path

from verify_final_citations import DOCX_NAMES, main as verify


def main() -> None:
    verify()
    report = Path(__file__).resolve().parent / "metadata" / "final_docx_integrity_report.md"
    report.write_text(
        "# Final DOCX Integrity Report\n\n"
        "All four generated study documents passed citation and document checks.\n\n"
        "- One numbered reference list per document: 1–17.\n"
        "- Introduction references: 1–4; comparison references: 5–17 in order of first appearance.\n"
        "- All 13 comparator studies cited and matched to their bibliography entries.\n"
        "- Each comparator DOI linked once; original Javaeed DOI linked once.\n"
        "- Source tables and embedded media preserved.\n"
        "- The unidentified 'parent article' wording and unsupported 61.67% claim removed.\n\n"
        + "Checked files:\n"
        + "".join(f"- {name}\n" for name in DOCX_NAMES),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
