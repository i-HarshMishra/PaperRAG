from typing import Any


def reconstruct_abstract(index: dict[str, list[int]] | None) -> str | None:
    if not index:
        return None
    all_positions = [position for positions in index.values() for position in positions]
    if not all_positions:
        return None
    words: list[str | None] = [None] * (max(all_positions) + 1)
    for word, positions in index.items():
        for position in positions:
            if 0 <= position < len(words):
                words[position] = word
    text = " ".join(word for word in words if word)
    return text or None


def source_link(work: dict[str, Any]) -> str | None:
    locations = [work.get("best_oa_location"), work.get("primary_location")]
    for location in locations:
        if location and location.get("landing_page_url"):
            return location["landing_page_url"]
    return work.get("doi") or work.get("id")


def normalize_work(work: dict[str, Any]) -> dict[str, Any]:
    authors = []
    for authorship in work.get("authorships") or []:
        author = (authorship or {}).get("author") or {}
        name = author.get("display_name")
        if name:
            authors.append(name)
    location = work.get("best_oa_location") or work.get("primary_location") or {}
    return {
        "id": work.get("id"),
        "title": work.get("title") or work.get("display_name") or "Untitled work",
        "authors": authors,
        "year": work.get("publication_year"),
        "abstract": reconstruct_abstract(work.get("abstract_inverted_index")),
        "license": location.get("license") or "Not reported",
        "source_link": source_link(work),
        "pdf_url": ((work.get("best_oa_location") or {}).get("pdf_url")
                    or ((work.get("primary_location") or {}).get("pdf_url"))),
    }
