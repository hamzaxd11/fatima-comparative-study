from __future__ import annotations

import json
import html
import re
from difflib import SequenceMatcher
from pathlib import Path

from urllib.parse import quote

import requests


META = Path("research_workspace/metadata")


def normalize_title(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", html.unescape(value or "").lower()).strip()


def main() -> None:
    source = META / "robust_included_studies.json"
    if not source.exists():
        source = META / "included_studies.json"
    items = json.loads(source.read_text(encoding="utf-8"))
    report = []
    for item in items:
        doi = item.get("doi")
        if not doi:
            report.append({"title": item.get("title"), "doi": None, "status": "missing"})
            continue
        try:
            encoded = quote(doi, safe="")
            handle = requests.get(f"https://doi.org/api/handles/{encoded}", timeout=30, headers={"User-Agent": "Mozilla/5.0"}).json()
            crossref = requests.get(f"https://api.crossref.org/works/{encoded}", timeout=30, headers={"User-Agent": "Mozilla/5.0"}).json()
            handle_valid = handle.get("responseCode") == 1
            crossref_valid = crossref.get("status") == "ok"
            message = crossref.get("message") or {}
            crossref_title = " ".join(message.get("title") or [])
            title_similarity = SequenceMatcher(None, normalize_title(item.get("title")), normalize_title(crossref_title)).ratio()
            title_match = title_similarity >= 0.95
            report.append(
                {
                    "title": item.get("title"),
                    "doi": doi,
                    "handle_valid": handle_valid,
                    "crossref_valid": crossref_valid,
                    "crossref_title": crossref_title,
                    "title_similarity": round(title_similarity, 4),
                    "title_match": title_match,
                    "status": "ok" if handle_valid and crossref_valid and title_match else "failed",
                }
            )
        except Exception as exc:  # noqa: BLE001
            report.append({"title": item.get("title"), "doi": doi, "status": "error", "error": str(exc)})
    (META / "doi_verification_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for entry in report:
        print(f"{entry['status']}: {entry.get('doi')} | handle={entry.get('handle_valid')} crossref={entry.get('crossref_valid')} title={entry.get('title_match')} | {entry.get('title')}")


if __name__ == "__main__":
    main()
