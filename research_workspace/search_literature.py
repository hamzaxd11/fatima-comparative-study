from __future__ import annotations

import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode

import requests


ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "research_workspace" / "metadata"
META.mkdir(parents=True, exist_ok=True)

YEAR_START = 2022
YEAR_END = 2026

QUERIES = [
    "knowledge attitude practice blood donation medical students Pakistan",
    "voluntary blood donation medical students Pakistan knowledge attitude",
    "blood donation medical students Lahore Pakistan",
    "blood donation health science students Pakistan knowledge attitude practice",
    "knowledge attitude practice blood donation medical students India Pakistan",
    "voluntary blood donation medical students South Asia knowledge attitude practice",
]


def inverted_index_to_text(index: dict | None) -> str:
    if not index:
        return ""
    words = []
    for word, positions in index.items():
        for pos in positions:
            words.append((pos, word))
    return " ".join(word for _, word in sorted(words))


def is_relevant(work: dict) -> bool:
    title = (work.get("title") or "").lower()
    abstract = inverted_index_to_text(work.get("abstract_inverted_index")).lower()
    haystack = f"{title} {abstract}"
    required = ["blood", "donation"]
    if not all(term in haystack for term in required):
        return False
    context_terms = [
        "medical student",
        "health science",
        "university student",
        "college student",
        "student",
        "pakistan",
        "india",
        "south asia",
    ]
    return any(term in haystack for term in context_terms)


def compact_work(work: dict, query: str) -> dict:
    authorships = work.get("authorships") or []
    authors = []
    countries = set()
    institutions = []
    for authorship in authorships[:12]:
        author = authorship.get("author") or {}
        name = author.get("display_name")
        if name:
            authors.append(name)
        for inst in authorship.get("institutions") or []:
            if inst.get("country_code"):
                countries.add(inst["country_code"])
            if inst.get("display_name"):
                institutions.append(inst["display_name"])

    source = ((work.get("primary_location") or {}).get("source") or {})
    doi = work.get("doi")
    if doi and doi.startswith("https://doi.org/"):
        doi = doi.replace("https://doi.org/", "")

    return {
        "query": query,
        "title": work.get("title"),
        "year": work.get("publication_year"),
        "publication_date": work.get("publication_date"),
        "authors": authors,
        "journal": source.get("display_name"),
        "doi": doi,
        "openalex_id": work.get("id"),
        "landing_page_url": ((work.get("primary_location") or {}).get("landing_page_url")),
        "pdf_url": ((work.get("primary_location") or {}).get("pdf_url")),
        "cited_by_count": work.get("cited_by_count"),
        "countries": sorted(countries),
        "institutions": sorted(set(institutions))[:8],
        "abstract": inverted_index_to_text(work.get("abstract_inverted_index")),
    }


def search_openalex(query: str) -> list[dict]:
    params = {
        "search": query,
        "filter": f"from_publication_date:{YEAR_START}-01-01,to_publication_date:{YEAR_END}-12-31",
        "per-page": 50,
        "sort": "relevance_score:desc",
        "mailto": "research@example.com",
    }
    url = "https://api.openalex.org/works?" + urlencode(params)
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.json().get("results") or []


def make_key(item: dict) -> str:
    if item.get("doi"):
        return f"doi:{item['doi'].lower()}"
    title = re.sub(r"\W+", " ", item.get("title") or "").strip().lower()
    return f"title:{title}"


def main() -> None:
    all_items = []
    search_log = ["# Literature Search Log", "", f"Date range: {YEAR_START}-01-01 to {YEAR_END}-12-31", "", "## OpenAlex Queries", ""]

    for query in QUERIES:
        results = search_openalex(query)
        relevant = [compact_work(work, query) for work in results if is_relevant(work)]
        all_items.extend(relevant)
        search_log.append(f"- `{query}`: {len(results)} results retrieved, {len(relevant)} preliminarily relevant")
        time.sleep(1)

    deduped = {}
    for item in all_items:
        deduped.setdefault(make_key(item), item)

    items = sorted(deduped.values(), key=lambda x: (x.get("year") or 0, x.get("cited_by_count") or 0), reverse=True)

    (META / "openalex_results.json").write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    (META / "search_log.md").write_text("\n".join(search_log) + "\n", encoding="utf-8")

    lines = ["# Candidate Comparator Studies", ""]
    for i, item in enumerate(items, 1):
        authors = ", ".join(item["authors"][:4])
        if len(item["authors"]) > 4:
            authors += ", et al."
        lines.extend([
            f"## {i}. {item['title']}",
            "",
            f"- Year: {item.get('year')}",
            f"- Authors: {authors}",
            f"- Journal: {item.get('journal') or 'Not available'}",
            f"- DOI: {item.get('doi') or 'Not available'}",
            f"- URL: {item.get('landing_page_url') or item.get('openalex_id')}",
            f"- PDF: {item.get('pdf_url') or 'Not available'}",
            f"- Cited by: {item.get('cited_by_count')}",
            f"- Countries: {', '.join(item.get('countries') or []) or 'Not available'}",
            "",
            item.get("abstract") or "No abstract available.",
            "",
        ])
    (META / "candidate_studies.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
