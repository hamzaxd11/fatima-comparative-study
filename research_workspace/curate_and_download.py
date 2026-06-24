from __future__ import annotations

import json
import re
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "research_workspace" / "metadata"
PAPERS = ROOT / "research_workspace" / "papers"
PAPERS.mkdir(parents=True, exist_ok=True)

INCLUDE_TITLES = [
    "KNOWLEDGE, ATTITUDE AND PRACTICE OF BLOOD DONATION AMONG MEDICAL STUDENTS",
    "Perception and Practices of University Students towards Blood Donation in Lahore Pakistan",
    "Blood Donation: Fears and Myths in Healthcare Workers of the Future",
    "Effect of educational interventions addressing blood groups and donation aspects on the knowledge and attitude of allied health sciences students",
    "KNOWLEDGE, ATTITUDE AND PRACTICES REGARDING BLOOD DONATION AMONG MEDICAL STUDENTS OF A PRIVATE MEDICAL COLLEGE, LAHORE",
    "Unveiling blood donation knowledge, attitude, and practices among 12,606 university students: a cross-sectional study across 16 countries",
    "Evaluation of the knowledge, attitude, and behavioral characteristics of medical students regarding blood donation",
    "Blood donation practices among medical students-A single centre study based in Ahmedabad, Gujarat",
    "Knowledge, attitudes and practices among medical students on blood donation",
    "Barriers of blood donation practices during the pandemic- KAP study on voluntary blood donation during the COVID-19 pandemic among undergraduate students in Karnataka",
]


def slugify(text: str, max_len: int = 85) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return slug[:max_len] or "paper"


def citation_key(item: dict) -> str:
    first_author = "study"
    if item.get("authors"):
        first_author = item["authors"][0].split()[-1]
    year = item.get("year") or "nd"
    topic = slugify(item.get("title") or "blood_donation", 24).lower()
    return re.sub(r"\W+", "", f"{first_author}{year}{topic}")


def escape_bib(value: str | None) -> str:
    return (value or "").replace("{", "\\{").replace("}", "\\}")


def to_bibtex(item: dict) -> str:
    key = citation_key(item)
    authors = " and ".join(item.get("authors") or [])
    fields = {
        "title": item.get("title"),
        "author": authors,
        "journal": item.get("journal"),
        "year": str(item.get("year") or ""),
        "doi": item.get("doi"),
        "url": item.get("landing_page_url") or item.get("openalex_id"),
    }
    lines = [f"@article{{{key},"]
    for field, value in fields.items():
        if value:
            lines.append(f"  {field} = {{{escape_bib(value)}}},")
    lines.append("}")
    return "\n".join(lines)


def download_pdf(item: dict) -> str:
    url = item.get("pdf_url")
    if not url:
        return "No PDF URL"
    filename = f"{item.get('year')}_{slugify(item.get('title') or 'paper')}.pdf"
    path = PAPERS / filename
    if path.exists() and path.stat().st_size > 1000:
        return str(path.relative_to(ROOT))
    try:
        response = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        if "pdf" not in content_type and not response.content.startswith(b"%PDF"):
            path.with_suffix(".download.txt").write_text(
                f"PDF URL did not return PDF content.\nURL: {url}\nContent-Type: {content_type}\n",
                encoding="utf-8",
            )
            return "PDF URL did not return PDF content"
        path.write_bytes(response.content)
        return str(path.relative_to(ROOT))
    except Exception as exc:  # noqa: BLE001
        fail_path = PAPERS / f"{filename}.download_error.txt"
        fail_path.write_text(f"URL: {url}\nError: {exc}\n", encoding="utf-8")
        return f"Download failed: {exc}"


def main() -> None:
    items = json.loads((META / "openalex_results.json").read_text(encoding="utf-8"))
    selected = []
    for title in INCLUDE_TITLES:
        match = next((item for item in items if (item.get("title") or "").strip().lower() == title.lower()), None)
        if match:
            selected.append(match)

    for item in selected:
        item["local_pdf_status"] = download_pdf(item)

    (META / "included_studies.json").write_text(json.dumps(selected, indent=2, ensure_ascii=False), encoding="utf-8")
    (META / "references.bib").write_text("\n\n".join(to_bibtex(item) for item in selected) + "\n", encoding="utf-8")

    lines = ["# Included Comparator Studies", ""]
    lines.append("Selection logic: Pakistan studies were prioritized, followed by South Asian or broad multicountry studies that directly support comparison of knowledge, attitudes, practice, gender differences, and barriers.")
    lines.append("")
    for i, item in enumerate(selected, 1):
        authors = ", ".join(item.get("authors", [])[:6])
        if len(item.get("authors", [])) > 6:
            authors += ", et al."
        lines.extend([
            f"## {i}. {item.get('title')}",
            "",
            f"- Year: {item.get('year')}",
            f"- Region/country codes: {', '.join(item.get('countries') or []) or 'Not available'}",
            f"- Authors: {authors}",
            f"- Journal/source: {item.get('journal')}",
            f"- DOI: {item.get('doi') or 'Not available'}",
            f"- URL: {item.get('landing_page_url') or item.get('openalex_id')}",
            f"- Local PDF/status: {item.get('local_pdf_status')}",
            f"- Cited by OpenAlex: {item.get('cited_by_count')}",
            "",
            f"Abstract/key metadata: {item.get('abstract') or 'No abstract available.'}",
            "",
        ])
    (META / "included_studies.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
