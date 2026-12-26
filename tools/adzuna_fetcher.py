"""
tools/adzuna_fetcher.py
Searches Adzuna (free tier) once for jobs matching the resume's keywords
and returns them all, unfiltered by company. Adzuna is used as an open
discovery source here -- not tied to a fixed company list -- since
Greenhouse/Lever already cover the specific companies we track directly.

QUERY SEMANTICS NOTE:
Adzuna's `what` parameter is an AND search -- every word must appear in the
job's title/description. We use `what_or` instead, which matches jobs
containing ANY of the given keywords, since requiring all resume keywords
(or a specific company name) to appear together in one posting is almost
never satisfied by real job text.
"""
import requests
from typing import List, Dict

from config import ADZUNA_APP_ID, ADZUNA_APP_KEY, ADZUNA_BASE_URL


def _format_job(job: Dict) -> Dict:
    return {
        "title": job.get("title", ""),
        "company": (job.get("company") or {}).get("display_name", ""),
        "location": (job.get("location") or {}).get("display_name", ""),
        "apply_url": job.get("redirect_url", ""),
        "source": "adzuna",
        "posted_at": job.get("created", ""),
        "description": job.get("description", ""),
    }


def fetch_adzuna_jobs(keywords: List[str], max_results: int = 100, max_pages: int = 3) -> List[Dict]:
    """
    Runs an Adzuna search using resume keywords (OR semantics) and returns
    the results directly, from any company Adzuna surfaces -- no filtering
    against a fixed company list.
    """
    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        raise RuntimeError("ADZUNA_APP_ID / ADZUNA_APP_KEY not set in environment.")

    query = " ".join(keywords[:6]).strip()
    if not query:
        # No resume keywords to search with -- nothing meaningful to fetch.
        return []

    all_results: List[Dict] = []
    for page in range(1, max_pages + 1):
        url = f"{ADZUNA_BASE_URL}/{page}"
        params = {
            "app_id": ADZUNA_APP_ID,
            "app_key": ADZUNA_APP_KEY,
            "what_or": query,  # OR across keywords, not AND
            "results_per_page": 50,
            "content-type": "application/json",
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            body = getattr(getattr(e, "response", None), "text", "")
            print(f"[adzuna_fetcher] Search request failed on page {page} "
                  f"(status={status}): {e} {body[:300]}")
            break

        page_results = payload.get("results", [])
        if not page_results:
            if page == 1:
                print(f"[adzuna_fetcher] Search query={query!r} returned 0 raw "
                      f"results (API-reported total count: {payload.get('count')}).")
            break

        all_results.extend(page_results)
        if len(all_results) >= max_results:
            break

    return [_format_job(job) for job in all_results[:max_results]]