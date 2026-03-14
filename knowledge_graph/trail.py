

import argparse
import asyncio
import hashlib
import json
import logging
import os
import random
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


S2_SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_REFS_URL = "https://api.semanticscholar.org/graph/v1/paper/{paper_id}/references"
S2_FIELDS = "paperId,title,authors,year,externalIds,openAccessPdf,url"
S2_REF_FIELDS = "paperId,title,authors,year,externalIds,openAccessPdf,url"
OA_SEARCH_URL = "https://api.openalex.org/works"

OUTPUT_DIR = Path("citation_trail_output")


def normalize_title(title: str) -> str:
    """Normalize a title for stable hashing."""

    normalized = unicodedata.normalize("NFKD", title.lower())
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = re.sub(r"[^a-z0-9 ]+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def normalize_doi(doi: str) -> str:
    """Canonicalize a DOI string."""

    cleaned = (doi or "").strip().lower()
    cleaned = re.sub(r"^https?://(dx\.)?doi\.org/", "", cleaned)
    cleaned = re.sub(r"^https?://doi\.org/", "", cleaned)
    return cleaned


def build_paper_id(title: str, doi: str = "") -> str:
    """Create a stable paper identifier based on DOI or normalized title."""

    stable_key = normalize_doi(doi) if doi else normalize_title(title)
    digest = hashlib.sha1(stable_key.encode()).hexdigest()[:16]
    return f"paper_{digest}"


def extract_oa_paper(raw: Dict[str, Any], level: int) -> Optional[Dict[str, Any]]:
    """Convert an OpenAlex work entry into a normalized paper dict."""

    title = (raw.get("display_name") or "").strip()
    if not title:
        return None

    source_id = (raw.get("id") or "").strip()
    authorships = raw.get("authorships", [])
    authors = [
        (author_item.get("author") or {}).get("display_name", "")
        for author_item in authorships
    ]
    year = str(raw.get("publication_year", ""))
    doi = normalize_doi(raw.get("doi") or "")
    best_oa_location = raw.get("best_oa_location") or {}
    primary_location = raw.get("primary_location") or {}
    pdf_url = (
        best_oa_location.get("pdf_url")
        or primary_location.get("pdf_url")
        or ""
    )
    paper_url = primary_location.get("landing_page_url") or source_id
    paper_id = build_paper_id(title, doi)

    return {
        "paper_id": paper_id,
        "source_id": source_id,
        "title": title,
        "authors": authors,
        "year": year,
        "doi": doi,
        "pdf_url": pdf_url,
        "paper_url": paper_url,
        "source": "openalex",
        "level": level,
    }


def is_relevant(paper: dict, query: str) -> bool:
    # check if paper is relevant to the original query

    # extract query keywords removing stop words
    stop = {
        'a','an','the','for','in','of','on','at','to',
        'and','or','is','are','was','were','be','been',
        'by','with','from','as','into','through','during',
        'what','how','when','where','which','that','this',
        'it','its','we','our','their','has','have','had'
    }
    query_words = set(query.lower().split()) - stop

    # get paper title and year
    title_lower = paper.get("title", "").lower()
    year = int(paper.get("year") or 0)

    # paper passes if ANY query keyword appears in title
    keyword_match = any(word in title_lower for word in query_words)

    # OR if paper is recent (2015+) — recent papers likely relevant
    # even if title uses different terminology
    recent = year >= 2015

    # OR if paper has a PDF URL — indicates it's a proper academic paper
    # not a tangential reference
    has_pdf = bool(paper.get("pdf_url", "").strip())

    return keyword_match or (recent and has_pdf)


def to_openalex_work_id(source_id: str) -> str:
    """Extract a work ID like W123 from an OpenAlex URL or ID value."""

    cleaned = (source_id or "").strip()
    if not cleaned:
        return ""
    if "/" in cleaned:
        return cleaned.rstrip("/").split("/")[-1]
    return cleaned


def openalex_params(base: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build request params and include optional polite-pool email if present."""

    params = dict(base or {})
    email = os.getenv("OPENALEX_EMAIL", "").strip()
    if email:
        params["mailto"] = email
    return params


async def fetch_openalex_work(
    client: httpx.AsyncClient, work_id: str, level: int
) -> Optional[Dict[str, Any]]:
    """Fetch one OpenAlex work by ID with retries."""

    url = f"{OA_SEARCH_URL}/{work_id}"
    for attempt in range(1, 6):
        try:
            response = await client.get(url, params=openalex_params(), timeout=20.0)
            if response.status_code == 429:
                wait_s = min(2 ** attempt, 30) + random.uniform(0.2, 0.8)
                logger.warning(
                    "OpenAlex rate-limited work lookup (429). Waiting %.1fs before retry %d.",
                    wait_s,
                    attempt + 1,
                )
                await asyncio.sleep(wait_s)
                continue
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return extract_oa_paper(response.json(), level=level)
        except Exception as exc:
            if attempt < 5:
                delay = min(2 ** attempt, 20)
                logger.warning(
                    "Retrying work fetch attempt %d in %ss... (%s)",
                    attempt + 1,
                    delay,
                    exc,
                )
                await asyncio.sleep(delay)
            else:
                logger.warning("OpenAlex work fetch failed for '%s': %s", work_id, exc)
    return None


async def search_initial_papers(
    client: httpx.AsyncClient, query: str, limit: int = 20
) -> List[Dict[str, Any]]:
    """Search OpenAlex for seed papers."""

    params = openalex_params(
        {
            "search": query,
            "per-page": limit,
            "select": "id,display_name,authorships,publication_year,doi,best_oa_location,primary_location,referenced_works",
        }
    )

    for attempt in range(1, 6):
        try:
            response = await client.get(OA_SEARCH_URL, params=params, timeout=20.0)
            if response.status_code == 429:
                wait_s = min(2 ** attempt, 30)
                wait_s += random.uniform(0.2, 0.8)
                logger.warning(
                    "OpenAlex rate-limited search (429). Waiting %.1fs before retry %d.",
                    wait_s,
                    attempt + 1,
                )
                await asyncio.sleep(wait_s)
                continue
            response.raise_for_status()
            payload = response.json()
            papers = [
                extract_oa_paper(raw, level=0)
                for raw in payload.get("results", [])
            ]
            results = [p for p in papers if p]
            logger.info("Found %d papers for query: %s", len(results), query)
            return results
        except Exception as exc:  # httpx + json errors
            if attempt < 5:
                delay = min(2 ** attempt, 20)
                logger.warning(
                    "Retrying search attempt %d in %ss... (%s)",
                    attempt + 1,
                    delay,
                    exc,
                )
                await asyncio.sleep(delay)
            else:
                logger.warning("Search failed for query '%s': %s", query, exc)
    return []


async def fetch_references(
    client: httpx.AsyncClient, paper: Dict[str, Any], limit: int = 20
) -> List[Dict[str, Any]]:
    """Fetch references cited by a paper using OpenAlex referenced_works."""

    source_id = paper.get("source_id", "")
    work_id = to_openalex_work_id(source_id)
    if not work_id:
        return []

    for attempt in range(1, 6):
        try:
            response = await client.get(
                f"{OA_SEARCH_URL}/{work_id}",
                params=openalex_params({"select": "referenced_works"}),
                timeout=20.0,
            )
            if response.status_code == 429:
                wait_s = min(2 ** attempt, 30)
                wait_s += random.uniform(0.2, 0.8)
                logger.warning(
                    "OpenAlex rate-limited references (429). Waiting %.1fs before retry %d.",
                    wait_s,
                    attempt + 1,
                )
                await asyncio.sleep(wait_s)
                continue
            response.raise_for_status()
            payload = response.json()
            ref_ids = [to_openalex_work_id(x) for x in payload.get("referenced_works", [])]
            ref_ids = [x for x in ref_ids if x][:limit]

            semaphore = asyncio.Semaphore(5)

            async def fetch_ref(ref_work_id: str) -> Optional[Dict[str, Any]]:
                async with semaphore:
                    await asyncio.sleep(0.15)
                    return await fetch_openalex_work(
                        client,
                        ref_work_id,
                        level=paper.get("level", 0) + 1,
                    )

            tasks = [asyncio.create_task(fetch_ref(ref_work_id)) for ref_work_id in ref_ids]
            resolved = await asyncio.gather(*tasks, return_exceptions=True)

            refs = []
            for item in resolved:
                if isinstance(item, dict):
                    refs.append(item)
            logger.info(
                "Fetched %d references for: %s", len(refs), paper.get("title", "")[:50]
            )
            return refs
        except Exception as exc:
            if attempt < 5:
                delay = min(2 ** attempt, 20)
                logger.warning(
                    "Retrying references attempt %d in %ss... (%s)",
                    attempt + 1,
                    delay,
                    exc,
                )
                await asyncio.sleep(delay)
            else:
                logger.warning(
                    "OpenAlex references failed for '%s': %s", paper.get("title", ""), exc
                )
    return []


async def run_trail(
    query: str, depth: int, max_per_level: int, initial_limit: int = 20
) -> Dict[str, Any]:
    """Main citation trail runner."""

    depth = min(depth, 3)
    max_per_level = min(max_per_level, 50)

    visited: set[str] = set()
    all_papers: List[Dict[str, Any]] = []
    levels: List[Dict[str, Any]] = []

    headers = {"User-Agent": "CitationTrail/1.0"}

    timeout = httpx.Timeout(connect=10.0, read=30.0, write=30.0, pool=30.0)

    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers=headers,
    ) as client:
        email = os.getenv("OPENALEX_EMAIL", "").strip()
        if email:
            logger.info("Using OPENALEX_EMAIL for OpenAlex polite pool: %s", email)
        else:
            logger.info("Set OPENALEX_EMAIL for better OpenAlex request priority.")
        print(f"\nSearching for seed papers: '{query}'")
        seed_papers = await search_initial_papers(client, query, initial_limit)

        for paper in seed_papers:
            paper_id = paper["paper_id"]
            if paper_id not in visited:
                visited.add(paper_id)
                all_papers.append(paper)

        print(f"Found {len(seed_papers)} seed papers")
        current_level_papers = seed_papers

        for level in range(1, depth + 1):
            print(
                f"\nLevel {level}: fetching references from {len(current_level_papers)} papers..."
            )

            semaphore = asyncio.Semaphore(3)

            async def fetch_one(paper_dict: Dict[str, Any]) -> List[Dict[str, Any]]:
                async with semaphore:
                    await asyncio.sleep(0.5)
                    return await fetch_references(client, paper_dict, limit=max_per_level)

            tasks = [asyncio.create_task(fetch_one(p)) for p in current_level_papers]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            new_papers: List[Dict[str, Any]] = []
            for result in results:
                if isinstance(result, list):
                    for paper_dict in result:
                        paper_id = paper_dict["paper_id"]
                        if paper_id not in visited:
                            visited.add(paper_id)
                            new_papers.append(paper_dict)
                else:
                    logger.warning("Skipping failed fetch result: %s", result)

            # filter out off-topic papers using relevance check
            new_papers = [p for p in new_papers if is_relevant(p, query)]

            # log how many were filtered
            logger.info(
                f"Level {level}: {len(new_papers)} relevant papers "
                f"after relevance filter"
            )

            new_papers = new_papers[:max_per_level]
            all_papers.extend(new_papers)

            levels.append(
                {
                    "level": level,
                    "papers_found": len(new_papers),
                    "paper_titles": [paper.get("title", "") for paper in new_papers[:10]],
                }
            )

            print(f"Level {level}: found {len(new_papers)} new papers")
            current_level_papers = new_papers

            if not new_papers:
                print(f"No new papers at level {level}, stopping early")
                break

    return {
        "query": query,
        "depth_requested": depth,
        "max_per_level": max_per_level,
        "timestamp": datetime.now().isoformat(),
        "total_papers": len(all_papers),
        "levels": [
            {
                "level": 0,
                "papers_found": len(seed_papers),
                "paper_titles": [paper.get("title", "") for paper in seed_papers[:10]],
            }
        ]
        + levels,
        "papers": all_papers,
    }


def save_results(results: Dict[str, Any], query: str) -> Path:
    """Persist results as JSON and return the output path."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    safe_query = re.sub(r"[^a-z0-9]+", "_", query.lower())[:40]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"citation_trail_{safe_query}_{timestamp}.json"
    output_path = OUTPUT_DIR / filename

    output_path.write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return output_path


def print_summary(results: Dict[str, Any]) -> None:
    """Pretty-print a short summary to stdout."""

    print("\n" + "=" * 60)
    print("CITATION TRAIL COMPLETE")
    print("=" * 60)
    print(f"Query: {results['query']}")
    print(f"Total papers discovered: {results['total_papers']}")
    print()
    print("By level:")
    for level_info in results.get("levels", []):
        level_num = level_info.get("level", 0)
        count = level_info.get("papers_found", 0)
        label = "Seed" if level_num == 0 else f"Level {level_num}"
        print(f"  {label}: {count} papers")
    print()
    print("Sample papers found:")
    for paper in results.get("papers", [])[:5]:
        year = paper.get("year", "?")
        title = paper.get("title", "?")[:70]
        print(f"  [{year}] {title}")
    if len(results.get("papers", [])) > 5:
        print(f"  ... and {len(results['papers']) - 5} more")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Citation Trail — follow citation networks from a research query"
    )
    parser.add_argument(
        "--query",
        "-q",
        type=str,
        required=True,
        help='Research topic to search. Example: "retrieval augmented generation"',
    )
    parser.add_argument(
        "--depth",
        "-d",
        type=int,
        default=1,
        help="How many levels deep to follow citations. Max 3. Default: 1",
    )
    parser.add_argument(
        "--max-per-level",
        "-m",
        type=int,
        default=10,
        help="Max new papers to collect per level. Max 50. Default: 10",
    )
    parser.add_argument(
        "--initial-limit",
        "-i",
        type=int,
        default=20,
        help="How many seed papers to fetch initially. Default: 20",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        type=str,
        default="citation_trail_output",
        help="Folder to save JSON results. Default: citation_trail_output",
    )

    args = parser.parse_args()

    global OUTPUT_DIR
    OUTPUT_DIR = Path(args.output_dir)

    print("\nCitation Trail")
    print(f"Query: {args.query}")
    print(f"Depth: {args.depth}")
    print(f"Max per level: {args.max_per_level}")

    results = asyncio.run(
        run_trail(
            query=args.query,
            depth=args.depth,
            max_per_level=args.max_per_level,
            initial_limit=args.initial_limit,
        )
    )

    print_summary(results)
    output_path = save_results(results, args.query)
    print(f"\nResults saved to: {output_path}\n")


if __name__ == "__main__":
    main()
