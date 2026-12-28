#!/usr/bin/env python3
"""Fetch a SciX library, calculate metrics, and write website-ready JSON."""

import json
import os
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

API = "https://api.adsabs.harvard.edu/v1"
LIBRARY_ID = "itgKW-LlQQaFw36p1N7ghA"

# Add any additional name variants used in your SciX author lists here.
# Match on surname + first initial to handle abbreviated author names.
AUTHOR_ALIASES = [
    "Weller, Miqaela",
    "Weller, M.",
    "Miqaela Weller",
    "M. Weller",
]
OUTPUT = "data/publications.json"


def api_request(path, token, params=None, method="GET", payload=None):
    url = API + path
    if params:
        url += "?" + urlencode(params)
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(
        url,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "miqaela-weller-github-pages-updater/1.0",
        },
    )
    try:
        with urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"SciX API returned HTTP {exc.code}: {details}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach SciX API: {exc}") from exc


def norm_author(value):
    return " ".join(str(value).casefold().replace(".", "").replace(",", " ").split())


def is_miqaela(author):
    candidate = norm_author(author)
    for alias in AUTHOR_ALIASES:
        target = norm_author(alias)
        # Match normalized full form or abbreviated surname + initial.
        if candidate == target:
            return True
        c = candidate.split()
        t = target.split()
        if len(c) >= 2 and len(t) >= 2 and c[0] == t[0] and c[1][:1] == t[1][:1]:
            return True
    return False


def get_library_bibcodes(token):
    result = api_request(f"/biblib/libraries/{LIBRARY_ID}", token)
    bibcodes = result.get("documents") or []
    # Preserve order while removing duplicate identifiers.
    return list(dict.fromkeys(b for b in bibcodes if b))


def get_paper_metadata(token, bibcodes):
    papers = []
    # Batch queries to keep URLs manageable.
    for start in range(0, len(bibcodes), 100):
        batch = bibcodes[start:start + 100]
        query = "bibcode:(" + " OR ".join(batch) + ")"
        result = api_request(
            "/search/query",
            token,
            params={
                "q": query,
                "fl": "bibcode,title,author,year,pub,doi,identifier,doctype",
                "rows": len(batch),
            },
        )
        papers.extend(result.get("response", {}).get("docs", []))
        time.sleep(0.15)

    # Search results may omit records; retain every library record in the total
    # by creating a minimal entry for any bibcode not returned by search.
    found = {p.get("bibcode"): p for p in papers if p.get("bibcode")}
    for bibcode in bibcodes:
        found.setdefault(bibcode, {"bibcode": bibcode, "title": ["Publication record"]})
    return [found[b] for b in bibcodes]


def author_position(authors):
    if isinstance(authors, str):
        authors = [authors]
    if not isinstance(authors, list):
        return None
    for index, author in enumerate(authors):
        if is_miqaela(author):
            return index + 1
    return None


def first_value(value, fallback=""):
    if isinstance(value, list):
        return value[0] if value else fallback
    return value if value is not None else fallback


def main():
    token = os.environ.get("SCIX_API_TOKEN")
    if not token:
        sys.exit("Missing SCIX_API_TOKEN environment variable.")

    bibcodes = get_library_bibcodes(token)
    if not bibcodes:
        sys.exit("SciX library returned no records; refusing to overwrite website data.")

    papers = get_paper_metadata(token, bibcodes)

    # SciX metrics endpoint accepts a list of bibcodes and returns library-level
    # indicators (including h-index) and citation statistics.
    metrics = api_request(
        "/metrics",
        token,
        method="POST",
        payload={"bibcodes": bibcodes, "types": ["basic", "citations", "indicators"]},
    )

    counts = {"first_author": 0, "second_author": 0, "other_coauthor": 0, "author_not_matched": 0}
    publication_list = []

    for paper in papers:
        authors = paper.get("author") or []
        position = author_position(authors)
        if position == 1:
            counts["first_author"] += 1
        elif position == 2:
            counts["second_author"] += 1
        elif position is not None:
            counts["other_coauthor"] += 1
        else:
            counts["author_not_matched"] += 1

        bibcode = paper.get("bibcode", "")
        title = first_value(paper.get("title"), "Untitled publication")
        publication_list.append({
            "title": title,
            "authors": authors,
            "year": first_value(paper.get("year"), ""),
            "journal": first_value(paper.get("pub"), ""),
            "bibcode": bibcode,
            "doi": first_value(paper.get("doi"), ""),
            "url": f"https://scixplorer.org/abs/{bibcode}/abstract" if bibcode else "",
            "author_position": position,
        })

    basic = metrics.get("basic stats", {})
    citations = metrics.get("citation stats", {})
    indicators = metrics.get("indicators", {})

    output = {
        "source": "SciX",
        "library_id": LIBRARY_ID,
        "library_url": f"https://scixplorer.org/user/libraries/{LIBRARY_ID}",
        "updated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_publications": len(bibcodes),
        "first_author": counts["first_author"],
        "second_author": counts["second_author"],
        "other_coauthor": counts["other_coauthor"],
        "author_not_matched": counts["author_not_matched"],
        "total_citations": citations.get("total number of citations"),
        "h_index": indicators.get("h"),
        "g_index": indicators.get("g"),
        "i10_index": indicators.get("i10"),
        "papers": publication_list,
        "metrics_raw": {
            "basic_stats": basic,
            "citation_stats": citations,
            "indicators": indicators,
            "skipped_bibcodes": metrics.get("skipped bibcodes", []),
        },
    }

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    print(
        f"Updated {OUTPUT}: {len(bibcodes)} library records; "
        f"{counts['first_author']} first-author, "
        f"{counts['second_author']} second-author, "
        f"{counts['other_coauthor']} other co-author; "
        f"{counts['author_not_matched']} unmatched author records."
    )
    if counts["author_not_matched"]:
        print("Check AUTHOR_ALIASES in scripts/update_scix.py for name variants.")
    if metrics.get("skipped bibcodes"):
        print(f"Warning: SciX had no metrics for {len(metrics['skipped bibcodes'])} bibcodes.")


if __name__ == "__main__":
    main()
