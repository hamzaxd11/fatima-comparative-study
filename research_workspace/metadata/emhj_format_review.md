# EMHJ Concise Manuscript Review

## Deliverable

- `research_workspace/outputs/abstract research - CONCISE JOURNAL - EMHJ.docx`
- Editable source: `research_workspace/outputs/abstract research - CONCISE JOURNAL - EMHJ.md`
- Preserved original: `research_workspace/outputs/abstract research - CONCISE JOURNAL.docx`

## Sources Used

- WHO Eastern Mediterranean Health Journal, *Information for authors* (2026): https://www.emro.who.int/emh-journal/authors/authors-information.html
- Local validated EMHJ implementation: `D:/Work/fatima/menstrual_hygiene/RESEARCH_PAPER - CONCISE JOURNAL.docx`
- Local formatter and validator: `D:/Work/fatima/menstrual_hygiene/scripts/markdown_to_docx.py` and `validate_manuscript_variants.py`
- Current EMHJ research-article examples were reviewed through the journal's 2026 issue page.

## Structural Checks

- Title: 13 words; maximum 15.
- Structured abstract: 224 words; maximum 250.
- Main text: 1738 words; maximum 3000.
- Displays: 3 tables and 0 figures; maximum combined total 5.
- References: 15; maximum 35.
- Citation style: sequential italic Arabic numerals in parentheses.
- First citation order: 1 through 15.
- Reference headings: exactly one `References` heading.
- Reference organization: one consolidated Vancouver list; no duplicate original/comparator subheadings.
- Comparative discussion: explicit `Comparison with recent studies` subsection within the Discussion, covering all 13 recent comparator studies.
- Typography: Times New Roman, 12 point, double-spaced.
- Layout: A4, one-inch margins, single column, dynamic page numbers.
- Navigation: all manuscript sections use real Word Heading styles; table captions are not headings.
- Explicit pagination controls: one title-page break and one `page-break-before` property on References; no consecutive page breaks.
- Microsoft Word pagination: 14 pages, verified by `research_workspace/verify_emhj_pagination.py`.
- Characters per page: 464, 1475, 1492, 1411, 908, 757, 303, 1676, 1811, 1378, 379, 1388, 1643, 260.
- Blank pages: none.
- Figures: the aggregate knowledge chart was omitted because all plotted values are retained in Table 2; the proposed attitude-score box plot was omitted because participant-level data were unavailable.
- Table of contents, Gantt chart, questionnaire and consent annexures: excluded from the journal manuscript.

## Authorship Change

`Muhammad Hamza Adnan` appears immediately after `Dr. Iram Arshad` in the author line, as requested.

## Reference Checks

- Fourteen DOI-bearing references passed DOI Handle, Crossref and normalized title matching; manuscript DOI/title/detail strings were also checked against the verifier's expected records. This verifies reference identity and core bibliographic fields, not whether every cited source proves each manuscript claim.
- The WHO report URL was corrected to its stable WHO IRIS record: https://iris.who.int/handle/10665/356165.
- Each DOI appears once as a clickable link.
- The reference list contains no duplicate `References` section.

## Scientific Corrections Preserved

- `30.12/40` is reported as a mean attitude score, not as 75.3% positive attitude.
- Female previous donation is reported as 26/117 (22.2%).
- The gender table is reported using the recalculated Pearson chi-square of 12.39 (P < 0.001).
- Welch tests were recalculated from published summary statistics and clearly labelled as reconstructed results.
- The unreproducible knowledge-attitude correlation is not presented as independently verified.
- Range-based questionnaire responses are not misrepresented as exact threshold selections.
- Comparator instruments and cross-sectional associations are not pooled or interpreted causally.

## Items Requiring Author Confirmation Before Submission

The file is formatted for EMHJ but is not ready to upload until the authors supply or confirm:

1. Corresponding-author name, postal address, email and telephone number.
2. Full author names, especially the surname/full publication name for `Ms. Maira`.
3. Author affiliations and author-to-affiliation mapping.
4. Arabic forms of all author names.
5. Ethics committee/institution, approval number and approval document.
6. Final participant-consent documentation.
7. Funding declaration.
8. Competing-interest declaration.
9. Individual author contributions and compliance with ICMJE authorship criteria.
10. Participant-level dataset, scoring key and statistical output needed to reconcile the original study's unresolved analysis issues.

## Verdict

The EMHJ formatting, heading, reference-consolidation and blank-page requirements pass. The listed authorship, ethics, declaration and source-analysis items remain mandatory pre-submission blockers and were not fabricated.
