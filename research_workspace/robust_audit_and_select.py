from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote

import fitz
import requests


ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "research_workspace" / "metadata"
PAPERS = ROOT / "research_workspace" / "papers_deep"
PAGES = ROOT / "research_workspace" / "article_pages"
TEXTS = ROOT / "research_workspace" / "paper_text"
for directory in [PAPERS, PAGES, TEXTS]:
    directory.mkdir(parents=True, exist_ok=True)

CUTOFF = date(2022, 7, 12)

PUBLISHER_DATES = {
    "10.2147/jbm.s446697": "2024-11-26",
}

PUBLISHER_PDF_URLS = {
    "10.71000/faq39r22": "https://insightsjhr.com/index.php/home/article/view/345/363",
    "10.52131/pjhss.2025.v13i4.2998": "https://journals.internationalrasd.org/index.php/pjhss/article/view/2998/1965",
}

STUDY_COUNTRIES = {
    "10.1038/s41598-024-58284-4": [
        "DZ", "BH", "EG", "GH", "IN", "IQ", "JO", "LY",
        "MA", "PK", "PS", "SA", "SD", "SY", "TR", "YE",
    ],
}

SELECTED_TITLES = [
    "KNOWLEDGE, ATTITUDE AND PRACTICE OF BLOOD DONATION AMONG MEDICAL STUDENTS",
    "Perception and Practices of University Students towards Blood Donation in Lahore Pakistan",
    "Blood Donation: Fears and Myths in Healthcare Workers of the Future",
    "Effect of educational interventions addressing blood groups and donation aspects on the knowledge and attitude of allied health sciences students",
    "KNOWLEDGE, ATTITUDE AND PRACTICES REGARDING BLOOD DONATION AMONG MEDICAL STUDENTS OF A PRIVATE MEDICAL COLLEGE, LAHORE",
    "Exploring Blood Donation: Perspectives among Undergraduate Students in Peshawar, Pakistan",
    "Blood Donation awareness and implementation among Undergraduate Medical Students of Sindh, Pakistan.",
    "Knowledge, Attitudes, and Practices toward Blood Donation among University Students in Rawalpindi",
    "EXAMINING UNDERGRADUATE STUDENTS’ AWARENESS, ATTITUDES, AND ACTIONS TOWARD VOLUNTARY BLOOD DONATION",
    "Unveiling blood donation knowledge, attitude, and practices among 12,606 university students: a cross-sectional study across 16 countries",
    "Future Doctor’s Perspective of Saving Lives through Blood Donation: A Cross-Sectional Study to Assess Knowledge, Attitude, and Blood Donation Practice among 2nd Year Medical Undergraduate Students",
    "KNOWLEDGE, ATTITUDE, AND PRACTICE TOWARDS VOLUNTARY BLOOD DONATION AND ASSOCIATE FACTORS AMONG KHULNA UNIVERSITY STUDENTS",
    "Barriers of blood donation practices during the pandemic- KAP study on voluntary blood donation during the COVID-19 pandemic among undergraduate students in Karnataka",
]


def slugify(text: str, max_len: int = 100) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")[:max_len] or "source"


def norm(text: str | None) -> str:
    return re.sub(r"\W+", " ", text or "").strip().lower()


def clean_html(html: str) -> str:
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text).strip()


def get_json(url: str) -> dict | None:
    try:
        response = requests.get(url, timeout=45, headers={"User-Agent": "Mozilla/5.0"})
        if response.status_code < 400:
            return response.json()
    except Exception:
        return None
    return None


def verify_doi(doi: str | None) -> dict:
    if not doi:
        return {"doi_present": False, "handle_valid": False, "crossref_valid": False, "resolver_status": None}
    result = {"doi_present": True, "doi": doi, "handle_valid": False, "crossref_valid": False, "resolver_status": None, "resolved_url": None}

    handle = get_json(f"https://doi.org/api/handles/{quote(doi, safe='')}")
    if handle:
        result["handle_response_code"] = handle.get("responseCode")
        result["handle_valid"] = handle.get("responseCode") == 1

    crossref = get_json(f"https://api.crossref.org/works/{quote(doi, safe='')}")
    if crossref and crossref.get("status") == "ok":
        result["crossref_valid"] = True
        message = crossref.get("message") or {}
        result["crossref_title"] = " ".join(message.get("title") or [])
        result["crossref_container"] = " ".join(message.get("container-title") or [])
        result["crossref_authors"] = [
            author.get("name") or " ".join(part for part in [author.get("given"), author.get("family")] if part)
            for author in message.get("author") or []
            if author.get("name") or author.get("given") or author.get("family")
        ]
        date_parts = ((message.get("published") or {}).get("date-parts") or [[]])[0]
        if date_parts:
            year = int(date_parts[0])
            result["crossref_publication_year"] = year
            result["crossref_publication_date_precision"] = ["year", "month", "day"][min(len(date_parts), 3) - 1]
            if len(date_parts) > 1:
                result["crossref_publication_month"] = int(date_parts[1])
            if len(date_parts) > 2:
                result["crossref_publication_date"] = date(year, int(date_parts[1]), int(date_parts[2])).isoformat()

    try:
        response = requests.get(f"https://doi.org/{doi}", allow_redirects=True, timeout=45, headers={"User-Agent": "Mozilla/5.0"})
        result["resolver_status"] = response.status_code
        result["resolved_url"] = response.url
        result["resolver_ok"] = response.status_code < 400
    except Exception as exc:  # noqa: BLE001
        result["resolver_error"] = str(exc)
        result["resolver_ok"] = False
    return result


def fetch_page(item: dict, slug: str) -> dict:
    url = f"https://doi.org/{item['doi']}" if item.get("doi") else item.get("url")
    if not url:
        return {"page_status": "no_url"}
    try:
        response = requests.get(url, allow_redirects=True, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        status = response.status_code
        result = {"page_status_code": status, "page_final_url": response.url}
        if status < 400:
            html_path = PAGES / f"{slug}.html"
            text_path = PAGES / f"{slug}.txt"
            html_path.write_text(response.text, encoding="utf-8", errors="ignore")
            text_path.write_text(clean_html(response.text), encoding="utf-8", errors="ignore")
            result["page_text_path"] = str(text_path.relative_to(ROOT))
            result["page_chars"] = len(text_path.read_text(encoding="utf-8", errors="ignore"))
        return result
    except Exception as exc:  # noqa: BLE001
        return {"page_status": "error", "page_error": str(exc)}


def download_pdf(item: dict, slug: str) -> dict:
    existing = PAPERS / f"{slug}.pdf"
    if existing.exists():
        result = {"pdf_status": "existing", "pdf_path": str(existing.relative_to(ROOT))}
        try:
            doc = fitz.open(existing)
            text = "\n".join(page.get_text() for page in doc)
            text_path = TEXTS / f"{slug}.txt"
            text_path.write_text(text, encoding="utf-8", errors="ignore")
            result.update({"pdf_pages": doc.page_count, "pdf_text_path": str(text_path.relative_to(ROOT)), "pdf_text_chars": len(text)})
        except Exception as exc:  # noqa: BLE001
            result["pdf_extract_error"] = str(exc)
        return result
    url = PUBLISHER_PDF_URLS.get((item.get("doi") or "").lower()) or item.get("pdf_url")
    if not url and item.get("doi"):
        # Some DOI landing pages expose PDFs poorly; use explicit URL only to avoid false downloads.
        return {"pdf_status": "no_pdf_url"}
    if not url:
        return {"pdf_status": "no_pdf_url"}
    try:
        response = requests.get(url, timeout=90, headers={"User-Agent": "Mozilla/5.0"})
        result = {"pdf_status_code": response.status_code, "pdf_url": url}
        if response.status_code >= 400:
            result["pdf_status"] = "http_error"
            return result
        if not response.content.startswith(b"%PDF"):
            result["pdf_status"] = "not_pdf"
            result["content_type"] = response.headers.get("content-type")
            return result
        pdf_path = PAPERS / f"{slug}.pdf"
        pdf_path.write_bytes(response.content)
        result["pdf_status"] = "downloaded"
        result["pdf_path"] = str(pdf_path.relative_to(ROOT))
        try:
            doc = fitz.open(pdf_path)
            text = "\n".join(page.get_text() for page in doc)
            text_path = TEXTS / f"{slug}.txt"
            text_path.write_text(text, encoding="utf-8", errors="ignore")
            result["pdf_pages"] = doc.page_count
            result["pdf_text_path"] = str(text_path.relative_to(ROOT))
            result["pdf_text_chars"] = len(text)
        except Exception as exc:  # noqa: BLE001
            result["pdf_extract_error"] = str(exc)
        return result
    except Exception as exc:  # noqa: BLE001
        return {"pdf_status": "error", "pdf_error": str(exc), "pdf_url": url}


def classify_region(item: dict) -> str:
    text = f"{item.get('title') or ''} {item.get('abstract') or ''}".lower()
    countries = set(item.get("countries") or [])
    if "16 countries" in text or ("multicenter" in text and "12,606" in text):
        return "International"
    if "PK" in countries or "pakistan" in text or any(city in text for city in ["lahore", "rawalpindi", "peshawar", "sindh", "wah medical"]):
        return "Pakistan"
    if countries & {"IN", "BD", "LK", "NP"} or any(term in text for term in ["india", "bangladesh", "karnataka", "khulna", "mangalore", "belagavi"]):
        return "South Asia"
    return "Other"


def evidence_status(item: dict, doi_result: dict, page_result: dict, pdf_result: dict) -> str:
    if pdf_result.get("pdf_text_chars", 0) > 2000:
        return "full_text_pdf_checked"
    if page_result.get("page_chars", 0) > 2000:
        return "article_page_checked"
    if item.get("abstract") and (doi_result.get("handle_valid") or doi_result.get("crossref_valid")):
        return "abstract_and_doi_checked"
    if item.get("abstract"):
        return "abstract_only"
    return "weak_metadata_only"


def main() -> None:
    all_results = json.loads((META / "deep_search_results.json").read_text(encoding="utf-8"))
    first_pass = json.loads((META / "openalex_results.json").read_text(encoding="utf-8"))
    for item in first_pass:
        if item.get("title") == "Blood Donation: Fears and Myths in Healthcare Workers of the Future":
            all_results.append(
                {
                    "source": "OpenAlex",
                    "query": item.get("query"),
                    "title": item.get("title"),
                    "publication_date": item.get("publication_date"),
                    "year": item.get("year"),
                    "authors": item.get("authors"),
                    "venue": item.get("journal"),
                    "doi": item.get("doi"),
                    "url": item.get("landing_page_url"),
                    "pdf_url": item.get("pdf_url"),
                    "citation_count": item.get("cited_by_count"),
                    "countries": item.get("countries"),
                    "abstract": item.get("abstract"),
                }
            )
    by_title = {norm(item.get("title")): item for item in all_results}
    selected = []
    missing = []
    for title in SELECTED_TITLES:
        item = by_title.get(norm(title))
        if item:
            selected.append(item)
        else:
            missing.append(title)

    audited = []
    for item in selected:
        slug = f"{item.get('publication_date', 'nd')}_{slugify(item.get('title') or 'paper')}"
        doi_result = verify_doi(item.get("doi"))
        page_result = fetch_page(item, slug)
        pdf_result = download_pdf(item, slug)
        verified_date = PUBLISHER_DATES.get((item.get("doi") or "").lower()) or doi_result.get("crossref_publication_date") or item["publication_date"]
        pub_date = date.fromisoformat(verified_date)
        enriched = dict(item)
        if doi_result.get("crossref_authors"):
            enriched["authors"] = doi_result["crossref_authors"]
        study_countries = STUDY_COUNTRIES.get((item.get("doi") or "").lower())
        if study_countries:
            enriched["affiliation_countries"] = enriched.get("countries", [])
            enriched["countries"] = study_countries
            enriched["country_metadata_note"] = "Study countries from the full-text Methods; affiliation countries retained separately."
        enriched.update(
            {
                "publication_date": verified_date,
                "region_class": classify_region(item),
                "within_4_year_window": pub_date >= CUTOFF,
                "doi_verification": doi_result,
                "page_fetch": page_result,
                "pdf_fetch": pdf_result,
                "evidence_status": evidence_status(item, doi_result, page_result, pdf_result),
            }
        )
        audited.append(enriched)

    audited = sorted(audited, key=lambda x: ({"Pakistan": 0, "South Asia": 1, "International": 2, "Other": 3}[x["region_class"]], x.get("publication_date") or ""))
    (META / "robust_included_studies.json").write_text(json.dumps(audited, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# Robust Literature and DOI Audit", "", f"Strict cutoff date: {CUTOFF.isoformat()}", ""]
    if missing:
        lines.extend(["## Missing Selected Titles", ""] + [f"- {title}" for title in missing] + [""])
    lines.extend(["## Selected Studies", ""])
    for i, item in enumerate(audited, 1):
        doi = item.get("doi_verification") or {}
        pdf = item.get("pdf_fetch") or {}
        page = item.get("page_fetch") or {}
        lines.extend(
            [
                f"### {i}. {item.get('title')}",
                "",
                f"- Publication date: {item.get('publication_date')}",
                f"- Region class: {item.get('region_class')}",
                f"- Source(s): {item.get('source')}",
                f"- Venue: {item.get('venue')}",
                f"- DOI: {item.get('doi') or 'Not available'}",
                f"- DOI handle valid: {doi.get('handle_valid')}",
                f"- DOI Crossref valid: {doi.get('crossref_valid')}",
                f"- DOI resolver status: {doi.get('resolver_status')} -> {doi.get('resolved_url')}",
                f"- Article page status: {page.get('page_status_code') or page.get('page_status')}",
                f"- PDF status: {pdf.get('pdf_status') or pdf.get('pdf_status_code')}",
                f"- Evidence status: {item.get('evidence_status')}",
                "",
                f"Abstract/summary: {item.get('abstract') or 'No abstract available.'}",
                "",
            ]
        )

    lines.extend(
        [
            "## Gaps Found",
            "",
            "- Some publisher servers block direct PDF downloads even when DOI metadata and article pages are available. These are retained only when the DOI/metadata and abstract are sufficient to verify the study details.",
            "- Non-regional comparator studies should be minimized because multiple Pakistan studies are now available from Lahore, Peshawar, Sindh, Rawalpindi, Wah, and allied-health settings.",
            "- Studies with weak metadata-only evidence should not be used for core comparisons unless no better regional evidence is available.",
        ]
    )
    (META / "robust_study_audit.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"Audited studies: {len(audited)}")
    print(f"Pakistan: {sum(1 for item in audited if item['region_class'] == 'Pakistan')}")
    print(f"South Asia: {sum(1 for item in audited if item['region_class'] == 'South Asia')}")
    print(f"All within cutoff: {all(item['within_4_year_window'] for item in audited)}")


if __name__ == "__main__":
    main()
