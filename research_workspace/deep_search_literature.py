from __future__ import annotations

import json
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

import requests


ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "research_workspace" / "metadata"
META.mkdir(parents=True, exist_ok=True)

CUTOFF = date(2022, 6, 24)
END = date(2026, 12, 31)

QUERIES = [
    '"blood donation" "medical students" Pakistan',
    '"blood donation" "MBBS" Pakistan',
    '"voluntary blood donation" Pakistan students',
    '"blood donation" Lahore students Pakistan',
    '"knowledge attitude practice" "blood donation" Pakistan students',
    '"blood donation" "future healthcare workers" Pakistan',
    '"blood donation" "allied health sciences" Lahore',
    '"blood donation" "Wah Medical College"',
    '"blood donation" "private medical college" Lahore',
    '"blood donation" "medical students" India Pakistan',
    '"voluntary blood donation" "medical students" South Asia',
]


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def normalize_title(title: str | None) -> str:
    return re.sub(r"\W+", " ", title or "").strip().lower()


def parse_date(value: str | None, year: int | None = None) -> str | None:
    if value:
        value = value[:10]
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            pass
    if year:
        return f"{year}-12-31"
    return None


def is_recent(publication_date: str | None) -> bool:
    if not publication_date:
        return False
    try:
        return CUTOFF <= date.fromisoformat(publication_date[:10]) <= END
    except ValueError:
        return False


def is_topic_relevant(title: str, abstract: str) -> bool:
    text = f"{title} {abstract}".lower()
    if not ("blood" in text and "donat" in text):
        return False
    if any(excluded in text for excluded in ["organ donation", "kidney donation", "sperm donation", "egg donation"]):
        if "blood donation" not in text:
            return False
    return any(
        term in text
        for term in [
            "medical student",
            "mbbs",
            "health science",
            "allied health",
            "university student",
            "undergraduate",
            "future healthcare",
            "college student",
            "student",
        ]
    )


def region_rank(item: dict) -> int:
    text = f"{item.get('title') or ''} {item.get('abstract') or ''} {item.get('venue') or ''}".lower()
    countries = set(item.get("countries") or [])
    if "PK" in countries or "pakistan" in text or "lahore" in text or "rawalpindi" in text or "wah medical" in text:
        return 0
    if countries & {"IN", "BD", "LK", "NP"} or any(term in text for term in ["india", "bangladesh", "south asia", "karnataka", "gujarat", "mangalore"]):
        return 1
    return 2


def openalex_abstract(index: dict | None) -> str:
    if not index:
        return ""
    words = []
    for word, positions in index.items():
        for pos in positions:
            words.append((pos, word))
    return " ".join(word for _, word in sorted(words))


def search_openalex(query: str) -> list[dict]:
    params = {
        "search": query,
        "filter": f"from_publication_date:{CUTOFF.isoformat()},to_publication_date:{END.isoformat()}",
        "per-page": 50,
        "sort": "relevance_score:desc",
        "mailto": "research@example.com",
    }
    response = requests.get("https://api.openalex.org/works?" + urlencode(params), timeout=60)
    response.raise_for_status()
    out = []
    for work in response.json().get("results") or []:
        source = ((work.get("primary_location") or {}).get("source") or {})
        authors = [((a.get("author") or {}).get("display_name")) for a in work.get("authorships") or []]
        countries = sorted({inst.get("country_code") for a in work.get("authorships") or [] for inst in a.get("institutions") or [] if inst.get("country_code")})
        doi = work.get("doi") or ""
        doi = doi.replace("https://doi.org/", "") if doi else None
        out.append(
            {
                "source": "OpenAlex",
                "query": query,
                "title": clean(work.get("title")),
                "publication_date": parse_date(work.get("publication_date"), work.get("publication_year")),
                "year": work.get("publication_year"),
                "authors": [a for a in authors if a],
                "venue": source.get("display_name"),
                "doi": doi,
                "url": ((work.get("primary_location") or {}).get("landing_page_url")) or work.get("id"),
                "pdf_url": ((work.get("primary_location") or {}).get("pdf_url")),
                "citation_count": work.get("cited_by_count"),
                "countries": countries,
                "abstract": openalex_abstract(work.get("abstract_inverted_index")),
            }
        )
    return out


def search_semantic_scholar(query: str) -> list[dict]:
    params = {
        "query": query,
        "limit": 50,
        "fields": "title,abstract,year,authors,venue,url,externalIds,openAccessPdf,citationCount,publicationDate",
    }
    response = requests.get("https://api.semanticscholar.org/graph/v1/paper/search?" + urlencode(params), timeout=60)
    if response.status_code == 429:
        time.sleep(3)
        response = requests.get("https://api.semanticscholar.org/graph/v1/paper/search?" + urlencode(params), timeout=60)
    response.raise_for_status()
    out = []
    for paper in response.json().get("data") or []:
        external = paper.get("externalIds") or {}
        pdf = paper.get("openAccessPdf") or {}
        out.append(
            {
                "source": "SemanticScholar",
                "query": query,
                "title": clean(paper.get("title")),
                "publication_date": parse_date(paper.get("publicationDate"), paper.get("year")),
                "year": paper.get("year"),
                "authors": [a.get("name") for a in paper.get("authors") or [] if a.get("name")],
                "venue": paper.get("venue"),
                "doi": external.get("DOI"),
                "url": paper.get("url"),
                "pdf_url": pdf.get("url"),
                "citation_count": paper.get("citationCount"),
                "countries": [],
                "abstract": clean(paper.get("abstract")),
            }
        )
    return out


def search_crossref(query: str) -> list[dict]:
    params = {
        "query.bibliographic": query,
        "filter": f"from-pub-date:{CUTOFF.isoformat()},until-pub-date:{END.isoformat()},type:journal-article",
        "rows": 50,
        "sort": "relevance",
        "mailto": "research@example.com",
    }
    response = requests.get("https://api.crossref.org/works?" + urlencode(params), timeout=60)
    response.raise_for_status()
    out = []
    for work in (response.json().get("message") or {}).get("items") or []:
        title = clean(" ".join(work.get("title") or []))
        abstract = re.sub(r"<[^>]+>", " ", work.get("abstract") or "")
        issued = work.get("published-print") or work.get("published-online") or work.get("created") or {}
        parts = (issued.get("date-parts") or [[None]])[0]
        pub_date = None
        if parts and parts[0]:
            month = parts[1] if len(parts) > 1 else 12
            day = parts[2] if len(parts) > 2 else 31
            try:
                pub_date = date(int(parts[0]), int(month), int(day)).isoformat()
            except ValueError:
                pub_date = f"{parts[0]}-12-31"
        authors = []
        for author in work.get("author") or []:
            name = clean(" ".join([author.get("given") or "", author.get("family") or ""]))
            if name:
                authors.append(name)
        out.append(
            {
                "source": "Crossref",
                "query": query,
                "title": title,
                "publication_date": pub_date,
                "year": int(pub_date[:4]) if pub_date else None,
                "authors": authors,
                "venue": clean(" ".join(work.get("container-title") or [])),
                "doi": work.get("DOI"),
                "url": work.get("URL"),
                "pdf_url": None,
                "citation_count": work.get("is-referenced-by-count"),
                "countries": [],
                "abstract": clean(abstract),
            }
        )
    return out


def search_europe_pmc(query: str) -> list[dict]:
    params = {
        "query": f"({query}) AND FIRST_PDATE:[{CUTOFF.isoformat()} TO {END.isoformat()}]",
        "format": "json",
        "pageSize": 50,
        "resultType": "core",
    }
    response = requests.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(params), timeout=60)
    response.raise_for_status()
    out = []
    for item in ((response.json().get("resultList") or {}).get("result") or []):
        full_text_urls = item.get("fullTextUrlList", {}).get("fullTextUrl", []) if isinstance(item.get("fullTextUrlList"), dict) else []
        pdf_url = next((u.get("url") for u in full_text_urls if (u.get("documentStyle") or "").lower() == "pdf"), None)
        out.append(
            {
                "source": "EuropePMC",
                "query": query,
                "title": clean(item.get("title")),
                "publication_date": parse_date(item.get("firstPublicationDate"), int(item["pubYear"]) if item.get("pubYear") else None),
                "year": int(item["pubYear"]) if item.get("pubYear") else None,
                "authors": [clean(a) for a in (item.get("authorString") or "").split(",") if clean(a)],
                "venue": item.get("journalTitle"),
                "doi": item.get("doi"),
                "url": item.get("fullTextUrlList", {}).get("fullTextUrl", [{}])[0].get("url") if isinstance(item.get("fullTextUrlList"), dict) and item.get("fullTextUrlList", {}).get("fullTextUrl") else None,
                "pdf_url": pdf_url,
                "citation_count": item.get("citedByCount"),
                "countries": [],
                "abstract": clean(item.get("abstractText")),
            }
        )
    return out


def main() -> None:
    results = []
    log = ["# Deep Literature Search Log", "", f"Cutoff date: {CUTOFF.isoformat()}", ""]
    for query in QUERIES:
        for name, func in [
            ("OpenAlex", search_openalex),
            ("SemanticScholar", search_semantic_scholar),
            ("Crossref", search_crossref),
            ("EuropePMC", search_europe_pmc),
        ]:
            try:
                found = func(query)
                relevant = [item for item in found if is_recent(item.get("publication_date")) and is_topic_relevant(item.get("title") or "", item.get("abstract") or "")]
                results.extend(relevant)
                log.append(f"- {name} `{query}`: {len(found)} found, {len(relevant)} relevant recent candidates")
            except Exception as exc:  # noqa: BLE001
                log.append(f"- {name} `{query}`: ERROR {exc}")
            time.sleep(0.8)

    deduped = {}
    for item in results:
        key = f"doi:{(item.get('doi') or '').lower()}" if item.get("doi") else f"title:{normalize_title(item.get('title'))}"
        existing = deduped.get(key)
        if not existing:
            deduped[key] = item
        else:
            if not existing.get("abstract") and item.get("abstract"):
                existing["abstract"] = item["abstract"]
            if not existing.get("pdf_url") and item.get("pdf_url"):
                existing["pdf_url"] = item["pdf_url"]
            if not existing.get("doi") and item.get("doi"):
                existing["doi"] = item["doi"]
            existing["source"] = ", ".join(sorted(set((existing.get("source") or "").split(", ") + [item.get("source") or ""])))

    ranked = sorted(
        deduped.values(),
        key=lambda item: (region_rank(item), -(item.get("citation_count") or 0), item.get("publication_date") or ""),
    )

    (META / "deep_search_results.json").write_text(json.dumps(ranked, indent=2, ensure_ascii=False), encoding="utf-8")
    (META / "deep_search_log.md").write_text("\n".join(log) + "\n", encoding="utf-8")

    lines = ["# Deep Search Candidate Studies", ""]
    for i, item in enumerate(ranked, 1):
        authors = ", ".join((item.get("authors") or [])[:5])
        if len(item.get("authors") or []) > 5:
            authors += ", et al."
        lines.extend(
            [
                f"## {i}. {item.get('title')}",
                "",
                f"- Source(s): {item.get('source')}",
                f"- Publication date: {item.get('publication_date')}",
                f"- Authors: {authors}",
                f"- Venue: {item.get('venue') or 'Not available'}",
                f"- DOI: {item.get('doi') or 'Not available'}",
                f"- URL: {item.get('url') or 'Not available'}",
                f"- PDF URL: {item.get('pdf_url') or 'Not available'}",
                f"- Region rank: {region_rank(item)}",
                f"- Citation count: {item.get('citation_count')}",
                "",
                item.get("abstract") or "No abstract available.",
                "",
            ]
        )
    (META / "deep_search_candidates.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
