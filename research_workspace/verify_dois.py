from __future__ import annotations

import json
from pathlib import Path

import requests


META = Path("research_workspace/metadata")


def main() -> None:
    items = json.loads((META / "included_studies.json").read_text(encoding="utf-8"))
    report = []
    for item in items:
        doi = item.get("doi")
        if not doi:
            report.append({"title": item.get("title"), "doi": None, "status": "missing"})
            continue
        url = f"https://doi.org/{doi}"
        try:
            response = requests.head(url, allow_redirects=True, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            if response.status_code >= 400:
                response = requests.get(url, allow_redirects=True, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            report.append(
                {
                    "title": item.get("title"),
                    "doi": doi,
                    "status_code": response.status_code,
                    "resolved_url": response.url,
                    "status": "ok" if response.status_code < 400 else "failed",
                }
            )
        except Exception as exc:  # noqa: BLE001
            report.append({"title": item.get("title"), "doi": doi, "status": "error", "error": str(exc)})
    (META / "doi_verification_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for entry in report:
        print(f"{entry['status']}: {entry.get('doi')} | {entry.get('title')}")


if __name__ == "__main__":
    main()
