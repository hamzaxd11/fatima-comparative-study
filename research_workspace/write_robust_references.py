from __future__ import annotations

import json
import re
from pathlib import Path


META = Path("research_workspace/metadata")


def key_for(item: dict) -> str:
    authors = item.get("authors") or ["Study"]
    first = re.sub(r"\W+", "", authors[0].split()[-1]) if authors else "Study"
    year = str(item.get("year") or item.get("publication_date", "0000")[:4])
    title_word = re.sub(r"\W+", "", (item.get("title") or "BloodDonation").split()[0])
    return f"{first}{year}{title_word}"


def bib_escape(value: str | None) -> str:
    return (value or "").replace("{", "\\{").replace("}", "\\}")


def main() -> None:
    items = json.loads((META / "robust_included_studies.json").read_text(encoding="utf-8"))
    entries = []
    for item in items:
        fields = {
            "title": item.get("title"),
            "author": " and ".join(item.get("authors") or []),
            "journal": item.get("venue"),
            "year": str(item.get("year") or item.get("publication_date", "")[:4]),
            "doi": item.get("doi"),
            "url": f"https://doi.org/{item.get('doi')}" if item.get("doi") else item.get("url"),
            "note": f"Region: {item.get('region_class')}; evidence: {item.get('evidence_status')}",
        }
        lines = [f"@article{{{key_for(item)},"]
        for field, value in fields.items():
            if value:
                lines.append(f"  {field} = {{{bib_escape(value)}}},")
        lines.append("}")
        entries.append("\n".join(lines))
    (META / "robust_references.bib").write_text("\n\n".join(entries) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
