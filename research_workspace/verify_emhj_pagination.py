from __future__ import annotations

import re
from pathlib import Path

import pythoncom
import win32com.client


ROOT = Path(__file__).resolve().parents[1]
DOCX = ROOT / "research_workspace" / "outputs" / "abstract research - CONCISE JOURNAL - EMHJ.docx"
EXPECTED_PAGES = 14

WD_GOTO_PAGE = 1
WD_GOTO_ABSOLUTE = 1
WD_STATISTIC_PAGES = 2


def visible_character_count(text: str) -> int:
    return len(re.sub(r"\s+", "", text.replace("\x07", "").replace("\x0c", "")))


def main() -> None:
    if not DOCX.exists():
        raise RuntimeError(f"Missing EMHJ DOCX: {DOCX}")

    pythoncom.CoInitialize()
    word = None
    document = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        document = word.Documents.OpenNoRepairDialog(
            str(DOCX.resolve()),
            ReadOnly=True,
            AddToRecentFiles=False,
            Visible=False,
        )
        document.Repaginate()
        page_count = document.ComputeStatistics(WD_STATISTIC_PAGES)
        character_counts = []
        for page_number in range(1, page_count + 1):
            start = document.GoTo(What=WD_GOTO_PAGE, Which=WD_GOTO_ABSOLUTE, Count=page_number).Start
            end = (
                document.GoTo(What=WD_GOTO_PAGE, Which=WD_GOTO_ABSOLUTE, Count=page_number + 1).Start
                if page_number < page_count
                else document.Content.End
            )
            character_counts.append(visible_character_count(document.Range(Start=start, End=end).Text))

        if page_count != EXPECTED_PAGES:
            raise RuntimeError(f"Expected {EXPECTED_PAGES} pages, found {page_count}")
        blank_pages = [index for index, count in enumerate(character_counts, start=1) if count == 0]
        if blank_pages:
            raise RuntimeError(f"Blank pages found: {blank_pages}")
        print(f"EMHJ_PAGINATION: PASS; pages={page_count}; characters_per_page={character_counts}")
    finally:
        if document is not None:
            document.Close(SaveChanges=False)
        if word is not None:
            word.Quit(SaveChanges=False)
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    main()
