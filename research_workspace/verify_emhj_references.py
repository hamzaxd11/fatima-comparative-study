from __future__ import annotations

import html
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote

import requests


ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "research_workspace" / "metadata"
MANUSCRIPT = ROOT / "research_workspace" / "outputs" / "abstract research - CONCISE JOURNAL - EMHJ.md"
REFERENCES = {
    "10.7759/cureus.7733": "Knowledge, Attitude, and Practice of Blood Donation Among Undergraduate Medical Students in Azad Kashmir",
    "10.51127/jamdc5i4oa06": "Knowledge, Attitude and Practices Regarding Blood Donation Among Medical Students of a Private Medical College, Lahore",
    "10.54393/pbmj.v7i04.1068": "Exploring Blood Donation: Perspectives among Undergraduate Students in Peshawar, Pakistan",
    "10.62118/jmmc.v15i1.465": "Blood Donation awareness and implementation among Undergraduate Medical Students of Sindh, Pakistan",
    "10.12669/pjms.40.10.8803": "Effect of educational interventions addressing blood groups and donation aspects on the knowledge and attitude of allied health sciences students",
    "10.2147/jbm.s446697": "Blood Donation: Fears and Myths in Healthcare Workers of the Future",
    "10.71000/faq39r22": "Examining Undergraduate Students' Awareness, Attitudes, and Actions Toward Voluntary Blood Donation",
    "10.62134/khatamuni.93": "Perception and Practices of University Students towards Blood Donation in Lahore Pakistan",
    "10.52131/pjhss.2025.v13i4.2998": "Knowledge, Attitudes, and Practices toward Blood Donation among University Students in Rawalpindi",
    "10.37939/jnah.v4i01.178": "Knowledge, Attitude and Practice of Blood Donation among Medical Students",
    "10.53808/kus.2022.icstem4ir.0056-se": "Knowledge, Attitude, and Practice towards Voluntary Blood Donation and Associate Factors among Khulna University Students",
    "10.18203/2394-6040.ijcmph20233784": "Barriers of blood donation practices during the pandemic- KAP study on voluntary blood donation during the COVID-19 pandemic among undergraduate students in Karnataka",
    "10.4103/jmms.jmms_104_22": "Future Doctor's Perspective of Saving Lives through Blood Donation: A Cross-Sectional Study to Assess Knowledge, Attitude, and Blood Donation Practice among 2nd Year Medical Undergraduate Students",
    "10.1038/s41598-024-58284-4": "Unveiling blood donation knowledge, attitude, and practices among 12,606 university students: a cross-sectional study across 16 countries",
}


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", html.unescape(value).lower()).strip()


def first_number(value: str) -> int | None:
    match = re.search(r"\d+", value)
    return int(match.group()) if match else None


def manuscript_details(line: str) -> dict[str, str]:
    match = re.search(r"\. (?P<year>\d{4})(?:;(?P<volume>[^(:.]+)(?:\((?P<issue>[^)]+)\))?)?(?::(?P<page>[^. ]+))?\.", line)
    return match.groupdict(default="") if match else {"year": "", "volume": "", "issue": "", "page": ""}


def main() -> None:
    manuscript = MANUSCRIPT.read_text(encoding="utf-8")
    reference_lines = re.findall(r"^(?:[1-9]|1[0-5])\. .+$", manuscript, re.MULTILINE)
    if len(reference_lines) != 15:
        raise RuntimeError("Expected 15 manuscript references")
    report = []
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0 EMHJ manuscript reference verifier"
    for doi, expected_title in REFERENCES.items():
        encoded = quote(doi, safe="")
        try:
            handle = session.get(f"https://doi.org/api/handles/{encoded}", timeout=30).json()
            crossref = session.get(f"https://api.crossref.org/works/{encoded}", timeout=30).json()
            message = crossref.get("message") or {}
            actual_title = " ".join(message.get("title") or [])
            similarity = SequenceMatcher(None, normalize(expected_title), normalize(actual_title)).ratio()
            matching_lines = [line for line in reference_lines if doi in line.lower()]
            manuscript_line = matching_lines[0] if len(matching_lines) == 1 else ""
            manuscript_title_match = normalize(expected_title) in normalize(manuscript_line)
            year_parts = (message.get("published") or message.get("issued") or {}).get("date-parts") or []
            year = str(year_parts[0][0]) if year_parts and year_parts[0] else ""
            volume = str(message.get("volume") or "")
            issue = str(message.get("issue") or "")
            page = str(message.get("page") or "")
            details = manuscript_details(manuscript_line)
            metadata_checks = {
                "year": not year or year == details["year"],
                "volume": not volume or first_number(volume) == first_number(details["volume"]),
                "issue": not issue or first_number(issue) == first_number(details["issue"]),
                "page_or_article": not page or normalize(page) == normalize(details["page"]),
            }
            authors = message.get("author") or []
            author_segment = normalize(manuscript_line.split(expected_title.split()[0], 1)[0])
            family_names = [normalize(author.get("family") or "").split()[-1] for author in authors[:6] if normalize(author.get("family") or "")]
            author_style_valid = all(re.search(rf"\b{re.escape(name)}\b", author_segment) for name in family_names) and (len(authors) <= 6 or "et al." in manuscript_line)
            entry = {
                "doi": doi,
                "expected_title": expected_title,
                "crossref_title": actual_title,
                "manuscript_reference": manuscript_line,
                "handle_valid": handle.get("responseCode") == 1,
                "crossref_valid": crossref.get("status") == "ok",
                "title_similarity": round(similarity, 4),
                "title_match": similarity >= 0.95,
                "manuscript_doi_unique": len(matching_lines) == 1,
                "manuscript_title_match": manuscript_title_match,
                "metadata_checks": metadata_checks,
                "author_style_valid": author_style_valid,
            }
            entry["status"] = "ok" if all((entry["handle_valid"], entry["crossref_valid"], entry["title_match"], entry["manuscript_doi_unique"], entry["manuscript_title_match"], all(metadata_checks.values()), author_style_valid)) else "failed"
        except Exception as exc:  # noqa: BLE001
            entry = {"doi": doi, "expected_title": expected_title, "status": "error", "error": str(exc)}
        report.append(entry)

    who_url = "https://iris.who.int/handle/10665/356165"
    who_response = session.get(who_url, timeout=30)
    who_reference = reference_lines[0]
    who_valid = who_response.ok and "Global status report on blood safety and availability 2021" in who_reference and who_url in who_reference
    summary = {
        "doi_references": report,
        "who_reference": {"url": who_url, "status_code": who_response.status_code, "manuscript_reference": who_reference, "valid": who_valid},
        "scope_note": "PASS verifies DOI/URL resolution, title identity, manuscript DOI-title pairing, available Crossref year/volume/issue/page fields, and Vancouver author truncation. It does not establish that every source proves every manuscript claim.",
        "all_valid": all(item["status"] == "ok" for item in report) and who_valid,
    }
    META.mkdir(parents=True, exist_ok=True)
    (META / "emhj_reference_verification.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# EMHJ Reference Verification", ""]
    for item in report:
        lines.append(f"- {item['status'].upper()}: `{item['doi']}`; Handle={item.get('handle_valid')}; Crossref={item.get('crossref_valid')}; title match={item.get('title_match')}; manuscript pairing={item.get('manuscript_title_match')}; core fields={all((item.get('metadata_checks') or {}).values())}")
    lines.extend(["", f"- WHO publication URL and manuscript pairing: HTTP {who_response.status_code}; valid={who_valid}", "", summary["scope_note"], "", f"Core reference identity/detail status: {'PASS' if summary['all_valid'] else 'FAIL'}"])
    (META / "emhj_reference_verification.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"EMHJ_REFERENCE_VERIFICATION: {'PASS' if summary['all_valid'] else 'FAIL'}")
    if not summary["all_valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
